'use strict';
function setupStructureTree(report) {
  const tree = report.querySelector('[data-tree]');
  const entries = [...tree.querySelectorAll('[data-entry]')].reverse();
  const branches = [...tree.querySelectorAll('details')];
  const search = report.querySelector('[data-tree-search]');
  const status = report.querySelector('[data-tree-status]');
  let beforeSearch = null;
  const meta = entries.map(entry => {
    const branch = entry.firstElementChild.matches('details') ? entry.firstElementChild : null;
    const context = branch || entry;
    const children = branch ? [...branch.querySelector(':scope > ul').children] : [];
    const label = context.querySelector(':scope > [data-match]').textContent;
    const path = context.querySelector(':scope > .entry-links > a')?.dataset.relative || '';
    return {entry, branch, children, text: (label + ' ' + path).toLowerCase()};
  });
  search.addEventListener('input', () => {
    const words = search.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) {
      entries.forEach(entry => { entry.hidden = false; });
      if (beforeSearch) branches.forEach((branch, i) => { branch.open = beforeSearch[i]; });
      beforeSearch = null;
      status.textContent = '';
      return;
    }
    if (!beforeSearch) beforeSearch = branches.map(branch => branch.open);
    let matches = 0;
    for (const {entry, branch, children, text} of meta) {
      const matched = words.every(word => text.includes(word));
      if (matched) matches++;
      const descendants = children.some(child => !child.hidden);
      entry.hidden = !matched && !descendants;
      if (branch) branch.open = descendants;
    }
    status.textContent = matches ? `${matches} matching entries` : 'No matching files or folders.';
  });
  report.querySelector('[data-expand]').onclick = () => branches.forEach(branch => { branch.open = !branch.closest('[data-entry]').hidden; });
  report.querySelector('[data-collapse]').onclick = () => branches.forEach((branch, i) => { branch.open = i === 0; });
}
if (document.body.classList.contains('offline')) setupStructureTree(document.getElementById('structure-report'));
