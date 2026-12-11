'use strict';

const $clean = id => document.getElementById(id);
const token = sessionStorage.getItem('dashboard-token') || '';
const PAGE = 150;
let model = null, source = null, destination = 0, latest = null, reviewCount = PAGE;
const pane = {
  actual: {expanded: new Set([0]), limit: PAGE},
  sandbox: {expanded: new Set([0]), limit: PAGE},
};

function html(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function button(text, action, label) {
  const node = html('button', text);
  node.type = 'button';
  if (label) node.setAttribute('aria-label', label);
  node.onclick = action;
  return node;
}

async function api(path, data) {
  const headers = {'X-Dashboard-Token': token};
  let response;
  try {
    response = await fetch(path, data === undefined ? {headers} : {
      method: 'POST', headers: {...headers, 'Content-Type': 'application/json'}, body: JSON.stringify(data),
    });
  } catch { throw Error('The local dashboard is not responding. Check that the launcher is still open.'); }
  if (!response.ok) throw Error((await response.json()).error || 'The scan request failed.');
  return response.json();
}

function resetPanes() {
  for (const config of Object.values(pane)) {
    config.expanded = new Set([0]);
    config.limit = PAGE;
  }
}

$clean('scan-form').onsubmit = async event => {
  event.preventDefault();
  if ($clean('scan').disabled) return;
  if (model?.steps.length && !window.confirm('Start a fresh scan and discard the staged sandbox changes?')) return;
  $clean('scan').disabled = $clean('scan-root').readOnly = $clean('workbench').inert = true;
  $clean('scan-status').textContent = 'Confirming the folder and scanning metadata…';
  try {
    const {root} = await api('/api/vault', {path: $clean('scan-root').value});
    const scan = await api('/api/deep-clean', {vault: root});
    model = new DeepCleanModel(scan.entries);
    source = null; destination = 0; latest = null;
    resetPanes();
    $clean('find-entry').value = '';
    $clean('scan-root').value = root;
    $clean('scan-status').textContent = (scan.complete ? 'Capture complete' : 'Incomplete capture. Check scan errors before planning') +
      ' · ' + new Date(scan.captured).toLocaleString() + ' · ' + scan.entries.length.toLocaleString() + ' entries';
    $clean('workbench').hidden = false;
    $clean('work-message').textContent = 'Pick an item and destination in Sandbox, or group files under the selected folder.';
    render();
  } catch (error) {
    $clean('scan-status').textContent = error.message + (model ? ' The workbench below still shows your previous capture.' : '');
  } finally { $clean('scan').disabled = $clean('scan-root').readOnly = $clean('workbench').inert = false; }
};

function treeRows(rows, config, query) {
  if (query) {
    return [...rows.values()].filter(row => model.path(row.id, rows).toLowerCase().includes(query))
      .map(row => [row, 0]);
  }
  const children = model.index(rows);
  const visible = [];
  const queue = [[rows.get(0), 0]];
  while (queue.length) {
    const [row, depth] = queue.pop();
    visible.push([row, depth]);
    if (config.expanded.has(row.id)) {
      const ordered = [...(children.get(row.id) || [])].sort((a,b) => a.kind === b.kind
        ? a.name.localeCompare(b.name) : a.kind === 'folder' ? -1 : b.kind === 'folder' ? 1 : a.kind.localeCompare(b.kind));
      for (let i = ordered.length - 1; i >= 0; i--) queue.push([ordered[i], depth + 1]);
    }
  }
  return visible;
}

function renderTree(key, focus) {
  const isSandbox = key === 'sandbox';
  const rows = isSandbox ? model.sandbox : model.actual;
  const query = $clean('find-entry').value.trim().toLowerCase();
  const config = pane[key], host = $clean(key + '-rows');
  const scroll = host.scrollTop;
  const visible = treeRows(rows, config, query);
  host.replaceChildren(...visible.slice(0, config.limit).map(([row, depth]) => {
    const path = model.path(row.id, rows);
    const item = html('li', undefined, 'clean-row' + (isSandbox && (source === row.id || destination === row.id) ? ' chosen' : ''));
    const indent = html('span', '│'.repeat(Math.min(depth, 10)), 'clean-indent');
    indent.setAttribute('aria-hidden', 'true');
    item.append(indent);
    if (row.kind === 'folder' && !row.excluded && !query) {
      const open = config.expanded.has(row.id);
      const toggle = button(open ? '▾' : '▸', () => {
        if (open) config.expanded.delete(row.id);
        else config.expanded.add(row.id);
        renderTree(key, `toggle-${row.id}`);
      }, (open ? 'Collapse ' : 'Expand ') + (row.id ? path : 'top folder'));
      toggle.setAttribute('aria-expanded', String(open));
      toggle.dataset.focus = `toggle-${row.id}`;
      item.append(toggle);
    } else item.append(html('span', '', 'clean-blank'));

    const label = html('div', undefined, 'clean-label');
    label.append(html('strong', row.name));
    if (query) label.append(html('small', path));
    const tags = [];
    if (row.virtual) tags.push('Virtual folder');
    if (isSandbox && model.actual.has(row.id) && model.actual.get(row.id).parent !== row.parent) tags.push('Staged move');
    if (row.hidden) tags.push('Hidden name');
    if (row.kind === 'file') tags.push((row.bytes ?? 0).toLocaleString() + ' bytes');
    if (row.excluded || row.kind === 'boundary') tags.push(row.reason || 'Excluded boundary');
    if (row.errors.length) tags.push('Scan error · ' + row.errors.join(' · '));
    if (tags.length) label.append(html('small', tags.join(' · '), row.errors.length || row.kind === 'boundary' || row.excluded ? 'tree-tag' : ''));
    item.append(label);
    if (isSandbox && model.accessible(row.id)) {
      const pick = (type, text, action, current) => {
        const control = button(text, action, text + ': ' + path);
        control.dataset.focus = `${type}-${row.id}`;
        control.setAttribute('aria-pressed', String(current));
        item.append(control);
      };
      if (row.id !== 0) pick('source', 'Pick item', () => { source = row.id; render(`source-${row.id}`); }, source === row.id);
      if (row.kind === 'folder') pick('dest', 'Pick folder', () => { destination = row.id; render(`dest-${row.id}`); }, destination === row.id);
    }
    return item;
  }));
  host.scrollTop = scroll;
  if (focus) host.querySelector(`[data-focus="${focus}"]`)?.focus();
  $clean(key + '-meta').textContent = `${Math.min(visible.length, config.limit).toLocaleString()} of ${visible.length.toLocaleString()} ${query ? 'matches' : 'visible entries'}`;
  $clean(key + '-more').hidden = visible.length <= config.limit;
}

function review() {
  const select = $clean('review-step');
  const choices = [...model.steps];
  if (latest && !choices.includes(latest)) choices.push(latest);
  select.replaceChildren(...choices.map((step, index) => {
    const option = html('option', `${index + 1}. ${step.label}`);
    option.value = index;
    return option;
  }));
  const index = choices.indexOf(latest);
  select.value = String(index);
  $clean('review-controls').hidden = !choices.length;
  select.onchange = () => { latest = choices[Number(select.value)]; reviewCount = PAGE; review(); };
  const total = [...model.sandbox.values()].filter(row => model.actual.has(row.id) && model.actual.get(row.id).parent !== row.parent).length;
  $clean('review-summary').textContent = model.steps.length
    ? `${model.steps.length} staged steps · ${total.toLocaleString()} items with a new parent · ${(model.sandbox.size - model.actual.size).toLocaleString()} virtual folders. No real changes.`
    : 'No staged changes. The actual tree is unchanged.';
  const result = $clean('review-results');
  result.replaceChildren();
  if (!latest) { $clean('review-more').hidden = true; return; }
  result.append(html('p', `${latest.changes.length.toLocaleString()} moved in this step · ${latest.created.length.toLocaleString()} proposed folders. Moving a folder carries its contents.`));
  if (latest.changes.length) {
    const table = html('table', undefined, 'clean-diff');
    const head = table.createTHead().insertRow();
    ['From (before this step)', 'To (after this step)'].forEach(text => {
      const header = html('th', text); header.scope = 'col'; head.append(header);
    });
    const tbody = table.createTBody();
    for (const change of latest.changes.slice(0, reviewCount)) {
      const row = tbody.insertRow();
      row.insertCell().textContent = change.from;
      row.insertCell().textContent = change.to;
    }
    result.append(table);
  }
  for (const [label, entries] of [['Name conflicts · left in place', latest.conflicts], ['Excluded, linked, or unreadable · left in place', latest.blocked]]) {
    if (!entries.length) continue;
    const detail = html('details');
    detail.append(html('summary', `${entries.length.toLocaleString()} ${label}`));
    const list = html('ul', undefined, 'review-list');
    list.append(...entries.slice(0, reviewCount).map(value => html('li', value)));
    detail.append(list);
    result.append(detail);
  }
  $clean('review-more').hidden = Math.max(latest.changes.length, latest.conflicts.length, latest.blocked.length) <= reviewCount;
}

function render(focus) {
  if (!model.sandbox.has(source)) source = null;
  if (!model.sandbox.has(destination)) destination = 0;
  $clean('picked-source').textContent = source === null ? 'No item picked' : model.path(source);
  $clean('picked-destination').textContent = destination === 0 ? 'Top folder' : model.path(destination);
  $clean('move').disabled = source === null || !model.accessible(destination);
  $clean('group').disabled = model.sandbox.get(destination)?.kind !== 'folder' || !model.accessible(destination);
  $clean('undo').disabled = $clean('reset').disabled = !model.steps.length;
  renderTree('actual'); renderTree('sandbox', focus); review();
}

function stage(action) {
  try {
    latest = action();
    reviewCount = PAGE;
    for (let row = model.sandbox.get(destination); row; row = model.sandbox.get(row.parent)) {
      pane.sandbox.expanded.add(row.id);
    }
    if (latest.created.length) pane.sandbox.expanded.add(latest.created[0]);
    $clean('work-message').textContent = latest.changes.length
      ? `Staged ${latest.changes.length.toLocaleString()} ${latest.changes.length === 1 ? 'item' : 'items'}. Review the paths in the Simulation Report.`
      : 'Nothing was staged. Check the Simulation Report for any skipped paths.';
    render();
  } catch (error) { $clean('work-message').textContent = error.message; }
}
$clean('move').onclick = () => stage(() => model.move(source, destination));
$clean('group').onclick = () => stage(() => model.group(destination));
$clean('undo').onclick = () => {
  const undone = model.undo();
  latest = model.steps.at(-1) || null;
  reviewCount = PAGE;
  $clean('work-message').textContent = `Undid ${undone.label.toLowerCase()} in the sandbox.`;
  render();
};
$clean('reset').onclick = () => {
  model.reset(); source = null; destination = 0; latest = null;
  resetPanes();
  $clean('work-message').textContent = 'Sandbox reset to the captured tree.';
  render();
};
$clean('find-entry').oninput = () => {
  pane.actual.limit = pane.sandbox.limit = PAGE;
  renderTree('actual'); renderTree('sandbox');
};
for (const key of Object.keys(pane)) {
  $clean(key + '-more').onclick = () => { pane[key].limit += PAGE; renderTree(key); };
}
$clean('review-more').onclick = () => { reviewCount += PAGE; review(); };

api('/api/state').then(data => {
  $clean('scan-root').value = data.root || data.suggested;
  $clean('scan-status').textContent = 'Choose a folder and scan when you’re ready. Nothing is scanned automatically.';
  $clean('scan').disabled = false;
}).catch(error => { $clean('scan-status').textContent = error.message; });
