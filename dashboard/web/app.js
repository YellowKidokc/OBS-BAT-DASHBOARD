'use strict';
const $ = id => document.getElementById(id);
const el = (tag, value, cls) => {
  const node = document.createElement(tag);
  if (value) node.textContent = value;
  if (cls) node.className = cls;
  return node;
};
const groups = ['All Actions', 'File Actions', 'Folder Actions', 'Markdown Actions',
  'Obsidian Links & Metadata', 'Health & Inventory', 'Conversion', 'History & Receipts'];
const token = location.hash.slice(1) || sessionStorage.getItem('dashboard-token') || '';
if (location.hash) {
  sessionStorage.setItem('dashboard-token', token);
  history.replaceState(null, '', '/');
}
let actions = [], jobs = [], group = groups[0], selected = null, root = '', busy = false;
const targets = new Map();

async function request(path, body) {
  const options = {headers: {'X-Dashboard-Token': token}};
  if (body !== undefined) {
    options.method = 'POST';
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(body);
  }
  let response;
  try { response = await fetch(path, options); }
  catch { throw new Error('The local dashboard is not responding. Is the launcher window still open?'); }
  if (!response.ok) throw new Error((await response.json()).error || 'The request could not be completed.');
  return response;
}
const api = async (path, body) => (await request(path, body)).json();
const inGroup = (a, g) => g === groups[0] || a.group === g || (g === 'Health & Inventory' && a.id === 'snapshot');

function renderCategories(focus = false) {
  $('categories').replaceChildren(...groups.map(g => {
    const b = el('button');
    b.type = 'button';
    b.setAttribute('aria-pressed', g === group);
    b.append(el('span', g), el('span', String(g === groups.at(-1) ? jobs.length : actions.filter(a => inGroup(a, g)).length)));
    b.onclick = () => { group = g; renderCategories(true); renderCards(); };
    return b;
  }));
  if (focus) $('categories').querySelector('[aria-pressed=true]')?.focus();
}
function jobButton(row, destination) {
  const b = el('button', `${row.action} · ${row.status}`);
  b.type = 'button';
  b.append(el('small', new Date(row.time).toLocaleString()));
  b.onclick = () => { showResult(row); if (destination) $('detail-title').focus(); };
  return b;
}
function renderCards(focus = false) {
  $('catalog-title').textContent = group;
  $('catalog-hint').textContent = group === groups.at(-1) ? 'Open a previous result without rerunning it.' : 'Select a card to inspect its scope and output.';
  const words = $('search').value.trim().toLowerCase().split(/\s+/);
  const entries = group === groups.at(-1)
    ? jobs.filter(j => words.every(w => `${j.action} ${j.status}`.toLowerCase().includes(w))).map(j => jobButton(j, true))
    : actions.filter(a => inGroup(a, group) && words.every(w => `${a.label} ${a.description} ${a.tags}`.toLowerCase().includes(w))).map(a => {
      const b = el('button', '', 'card' + (a.target ? '' : ' planned'));
      b.type = 'button';
      b.disabled = !a.target;
      b.setAttribute('aria-pressed', selected?.id === a.id);
      const title = el('h3', a.label);
      title.append(el('span', a.state, 'badge'));
      b.append(title, el('p', a.description));
      b.onclick = () => { selected = a; renderCards(true); renderDetail(); };
      return b;
    });
  $('cards').replaceChildren(...(entries.length ? entries : [el('p', group === groups.at(-1) && !jobs.length ? 'No runs yet.' : 'Nothing matches your search.', 'empty')]));
  if (focus) {
    if (matchMedia('(max-width: 700px)').matches) $('detail-title').focus();
    else $('cards').querySelector('[aria-pressed=true]')?.focus();
  }
}
const details = {
  snapshot: ['Folder relative to vault', 'Leave blank for the whole confirmed vault. Excludes .git and .obsidian contents and does not follow links. Produces HTML and JSON.'],
  sha256: ['File relative to vault', 'Example: Notes/reference.pdf. Reads one file and returns a SHA-256 checksum.'],
  markdown: ['Note relative to vault', 'Example: Notes/Welcome.md. Reads one UTF-8 note and returns top-level headings and YAML status, without frontmatter values.']
};
function renderDetail() {
  $('detail-title').textContent = selected.label;
  $('detail-desc').textContent = 'Read-only · ' + selected.description;
  $('run-form').hidden = false;
  $('target-label').textContent = details[selected.id][0];
  $('target-hint').textContent = details[selected.id][1];
  $('target').required = selected.target !== 'folder';
  $('target').value = targets.get(selected.id) || '';
  syncControls();
}
function syncControls() {
  $('inspect').disabled = busy || !root || $('vault').value !== root || !selected;
  $('confirm').disabled = busy;
  $('vault').readOnly = busy;
}
function showResult(row) {
  $('result-status').textContent = `${row.status} · ${row.action}`;
  const nodes = [el('p', 'Vault: ' + row.vault), el('p', 'Target: ' + row.target), el('pre', row.summary)];
  if (row.report) {
    nodes.push(el('p', 'Saved to: ' + row.report_path));
    for (const name of row.report === 'snapshot.html' ? ['snapshot.html', 'snapshot.json'] : [row.report]) {
      const b = el('button', 'Download ' + name);
      b.type = 'button';
      b.onclick = async () => {
        try {
          const response = await request(`/api/report/${row.id}/${name}`);
          const url = URL.createObjectURL(await response.blob());
          const a = el('a');
          a.href = url;
          a.download = name;
          a.click();
          setTimeout(() => URL.revokeObjectURL(url), 30000);
        } catch (error) { $('result-status').textContent = error.message; }
      };
      nodes.push(b);
    }
  } else nodes.push(el('p', 'No report was created.'));
  $('result-body').replaceChildren(...nodes);
}
function renderHistory() {
  $('history').replaceChildren(...(jobs.length ? jobs.map(j => jobButton(j, false)) : [el('p', 'Completed and failed jobs will appear here.')]));
}
$('search').oninput = () => renderCards();
$('vault').oninput = () => {
  $('vault-status').textContent = $('vault').value === root && root ? 'Confirmed for this session · ' + root : 'Confirm this folder before running an action.';
  syncControls();
};
$('target').oninput = () => targets.set(selected.id, $('target').value);
$('vault-form').onsubmit = async event => {
  event.preventDefault();
  if (busy) return;
  busy = true;
  syncControls();
  try {
    const answer = await api('/api/vault', {path: $('vault').value});
    root = $('vault').value = answer.root;
    $('vault-status').textContent = 'Confirmed for this session · ' + root;
  } catch (error) { $('vault-status').textContent = error.message; }
  finally { busy = false; syncControls(); }
};
$('run-form').onsubmit = async event => {
  event.preventDefault();
  if ($('inspect').disabled) return;
  const action = selected, target = $('target').value;
  busy = true;
  syncControls();
  $('result-status').textContent = 'Inspecting ' + action.label + '…';
  $('result-body').replaceChildren();
  try {
    const row = await api('/api/run', {action: action.id, target, vault: root});
    jobs = [row, ...jobs].slice(0, 10);
    showResult(row);
    renderHistory();
    // Update the count without replacing a focused category button.
    const count = $('categories').lastElementChild?.lastElementChild;
    if (count) count.textContent = String(jobs.length);
    if (group === groups.at(-1)) renderCards();
  } catch (error) { $('result-status').textContent = error.message; }
  finally { busy = false; syncControls(); }
};

async function init() {
  try {
    const data = await api('/api/state');
    root = data.root;
    $('vault').value = root || data.suggested;
    if (root) $('vault-status').textContent = 'Confirmed for this session · ' + root;
    else if (data.suggested) $('vault-status').textContent = 'Folder preselected. Confirm it to enable inspection. No scan has started.';
    actions = data.actions;
    jobs = data.history;
    renderCategories();
    renderCards();
    renderHistory();
    if (jobs.length) showResult(jobs[0]);
  } catch (error) { $('vault-status').textContent = error.message; }
}
init();
