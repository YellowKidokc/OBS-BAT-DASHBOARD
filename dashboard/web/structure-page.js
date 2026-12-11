'use strict';
const structureToken = sessionStorage.getItem('dashboard-token') || '';
const structureForm = document.getElementById('structure-form');
const structureRoot = document.getElementById('structure-root');
const structureStatus = document.getElementById('structure-status');
const structureSave = document.getElementById('structure-save');
const structureCapture = document.getElementById('structure-capture');
const structureOutput = document.getElementById('structure-output');
let saved = null, editSelection = null, editPlan = null, editBusy = false;
const byId = id => document.getElementById(id);
const editPanel = byId('folder-edit');
const editForm = byId('edit-form');
const editName = byId('edit-name');
const editResult = byId('edit-result');
const editApply = byId('edit-apply');

function clearPreview() {
  editPlan = null;
  byId('edit-plan').hidden = true;
  editApply.disabled = true;
}
function closeEdit(restoreFocus = false) {
  const opener = editSelection?.opener;
  editSelection = null;
  editPanel.hidden = true;
  clearPreview();
  if (restoreFocus) opener?.focus();
}
function editMessage(...lines) {
  editResult.hidden = false;
  editResult.replaceChildren(...lines.filter(Boolean).map(text => {
    const line = document.createElement('p');
    line.textContent = text;
    return line;
  }));
}
function startEdit(selection) {
  if (editBusy || structureCapture.disabled) return;
  clearPreview();
  editResult.hidden = true;
  editSelection = selection;
  byId('edit-title').textContent = selection.action === 'create' ? 'Create Folder' : 'Rename';
  byId('edit-selected').textContent = selection.path;
  editName.value = '';
  editPanel.hidden = false;
  editName.focus();
}
function busyEdit(busy) {
  editBusy = busy;
  structureCapture.disabled = editName.readOnly = byId('edit-preview').disabled =
    byId('edit-cancel').disabled = busy;
  editApply.disabled = busy || !editPlan;
}
editName.oninput = clearPreview;
byId('edit-cancel').onclick = () => closeEdit(true);

async function structureRequest(path, body) {
  const headers = {'X-Dashboard-Token': structureToken};
  let response;
  try {
    response = await fetch(path, body === undefined ? {headers} : {
      method: 'POST', headers: {...headers, 'Content-Type': 'application/json'}, body: JSON.stringify(body)
    });
  } catch {
    throw Error('The local dashboard is not responding. Check that the launcher is still open.');
  }
  if (!response.ok) throw Error((await response.json()).error || 'The dashboard request failed.');
  return response;
}
const structureAPI = async (path, body) => (await structureRequest(path, body)).json();

structureForm.onsubmit = async event => {
  event.preventDefault();
  if (structureCapture.disabled) return;
  closeEdit();
  structureCapture.disabled = structureSave.disabled = structureRoot.readOnly = true;
  structureOutput.replaceChildren();
  structureStatus.textContent = 'Confirming the folder…';
  saved = null;
  try {
    const confirmation = await structureAPI('/api/vault', {path: structureRoot.value});
    const captured = structureRoot.value = confirmation.root;
    structureStatus.textContent = 'Capturing the folder tree…';
    const row = await structureAPI('/api/structure', {vault: captured});
    if (!row.report) throw Error(row.summary);
    const html = await (await structureRequest(`/api/report/${row.id}/folder-structure.html`)).text();
    const doc = new DOMParser().parseFromString(html, 'text/html');
    const report = doc.getElementById('structure-report');
    if (!report) throw Error('The saved HTML did not contain a folder tree.');
    structureOutput.replaceChildren(report);
    setupStructureTree(report);
    for (const link of report.querySelectorAll('a[data-relative],a[data-launcher]')) {
      const {relative, kind, launcher} = link.dataset;
      // The live page only reveals validated directories through the local backend.
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = launcher || kind === 'file' ? 'Reveal in folder' : 'Open folder';
      button.onclick = async () => {
        try {
          const result = await structureAPI('/api/reveal', {vault: captured, target: relative || '',
            kind: launcher ? 'launcher' : kind});
          structureStatus.textContent = result.status;
        } catch (error) { structureStatus.textContent = error.message; }
      };
      const links = link.parentElement;
      link.replaceWith(button);
      // Add operations only to captured tree rows, not to the offline copy,
      // fixed launcher shortcut, or excluded and linked boundaries.
      const row = links.closest('[data-entry]');
      if (row && relative && !row.hasAttribute('data-no-edit')) {
        const addEdit = (label, action) => {
          const opener = document.createElement('button');
          opener.type = 'button';
          opener.textContent = label;
          const path = links.querySelector('.entry-path').textContent;
          opener.setAttribute('aria-label', `${label}: ${path}`);
          opener.onclick = () => startEdit({action, kind, target: relative, vault: captured, path, opener});
          links.append(opener);
        };
        if (kind === 'folder') addEdit('Create Folder', 'create');
        if (relative !== '.') addEdit('Rename', 'rename');
      }
    }
    saved = html;
    structureSave.disabled = false;
    structureStatus.textContent = `${row.summary} Saved locally at ${row.report_path}`;
  } catch (error) { structureStatus.textContent = error.message; }
  finally { structureCapture.disabled = structureRoot.readOnly = false; }
};


editForm.onsubmit = async event => {
  event.preventDefault();
  if (!editSelection || editBusy) return;
  clearPreview();
  busyEdit(true);
  try {
    const {action, kind, target, vault} = editSelection;
    editPlan = await structureAPI('/api/edit-preview', {action, kind, target, vault, name: editName.value});
    const paths = byId('edit-paths');
    paths.replaceChildren();
    for (const [label, value] of [['Parent folder', editPlan.parent], ['From', editPlan.source],
      [editPlan.source ? 'To' : 'New folder', editPlan.destination]]) {
      if (!value) continue;
      const term = document.createElement('dt');
      term.textContent = label;
      const path = document.createElement('dd');
      path.className = 'entry-path';
      path.textContent = value;
      paths.append(term, path);
    }
    byId('edit-warning').textContent = editPlan.warning + ' This preview expires in five minutes.';
    editApply.textContent = editPlan.source ? 'Apply rename' : 'Create folder now';
    byId('edit-plan').hidden = false;
    editMessage('Preview ready. Nothing has changed.');
  } catch (error) { editMessage(error.message); }
  finally { busyEdit(false); }
};

editApply.onclick = async () => {
  if (!editPlan || !editSelection || editBusy) return;
  const preview = editPlan.id, vault = editSelection.vault;
  clearPreview();
  busyEdit(true);
  let completed = false;
  editMessage('Applying the reviewed change…');
  try {
    const row = await structureAPI('/api/edit-apply', {preview, vault});
    editMessage(row.summary, 'Receipt: ' + row.receipt, row.recovery);
    if (row.status === 'Completed') {
      closeEdit();
      completed = true;
    }
  } catch (error) {
    editMessage(error.message, 'If the connection dropped during Apply, inspect the folder before trying again.');
  } finally { busyEdit(false); }
  if (completed) {
    // Keep the edited root even if the top-folder text was changed meanwhile.
    structureRoot.value = vault;
    editResult.tabIndex = -1;
    editResult.focus();
    structureForm.requestSubmit();
  }
};

structureSave.onclick = () => {
  if (!saved) return;
  const url = URL.createObjectURL(new Blob([saved], {type: 'text/html;charset=utf-8'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'folder-structure.html';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
};

structureAPI('/api/state').then(state => {
  structureRoot.value = state.root || state.suggested;
  structureCapture.disabled = false;
  structureStatus.textContent = 'Ready. Confirm and capture to build the page.';
}).catch(error => { structureStatus.textContent = error.message; });
