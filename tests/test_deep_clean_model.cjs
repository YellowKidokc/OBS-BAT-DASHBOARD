const test = require('node:test');
const assert = require('node:assert/strict');
const Model = require('../dashboard/web/deep-clean-model.js');

const row = (id, parent, name, kind = 'file', rest = {}) => ({id, parent, name, kind, errors: [], ...rest});
const fixture = () => new Model([
  row(0, null, 'Demo', 'folder'), row(1, 0, 'Documents', 'folder'), row(2, 0, 'Archive', 'folder'),
  row(3, 1, 'One.MD'), row(4, 1, 'Budget.pdf'), row(5, 2, 'BUDGET.PDF'), row(6, 0, '.env'),
  row(7, 0, 'Outside', 'boundary'), row(8, 1, 'Subfolder', 'folder'), row(9, 8, 'Report.PDF'),
  row(10, 0, '.obsidian', 'folder', {excluded: true}), row(11, 1, 'Locked', 'folder', {errors: ['No access']}),
  row(12, 2, 'Photo.JPG'),
]);

test('moves reuse identity, update descendants, and support undo', () => {
  const m = fixture();
  const baseline = JSON.stringify([...m.actual]);
  assert.throws(() => m.move(1, 8), /descendants/);
  assert.throws(() => m.move(5, 1), /matching name/);
  assert.throws(() => m.move(3, 7), /accessible destination/);
  assert.throws(() => m.move(1, 2), /unreadable entry/);
  const stage = m.move(8, 2);
  assert.equal(stage.changes[0].to, 'Archive/Subfolder');
  assert.equal(m.path(9), 'Archive/Subfolder/Report.PDF');
  assert.equal(m.path(9, m.actual), 'Documents/Subfolder/Report.PDF');
  m.undo();
  assert.equal(JSON.stringify([...m.sandbox]), baseline);
  assert.equal(JSON.stringify([...m.actual]), baseline);
});

test('groups case-insensitive extensions, skips every duplicate and boundary, and undoes as one step', () => {
  const m = fixture();
  const step = m.group(0);
  assert.equal(step.changes.length, 4);
  assert.deepEqual(step.conflicts.sort(), ['Archive/BUDGET.PDF', 'Documents/Budget.pdf']);
  assert.deepEqual(step.blocked.sort(), ['.obsidian', 'Documents/Locked', 'Outside']);
  assert.equal(m.path(3), 'By Extension/EXT MD/One.MD');
  assert.equal(m.path(9), 'By Extension/EXT PDF/Report.PDF');
  assert.equal(m.path(6), 'By Extension/No Extension/.env');
  assert.equal(m.path(5), 'Archive/BUDGET.PDF');
  assert.throws(() => m.group(0), /already exists/);
  m.undo();
  assert.equal(m.sandbox.size, m.actual.size);
  m.group(0);
  m.reset();
  assert.deepEqual([...m.sandbox], [...m.actual]);
});

test('groups a selected branch only, including a previously staged move', () => {
  const m = fixture();
  m.move(3, 2);
  const step = m.group(2);
  assert.equal(step.changes.length, 3);
  assert.equal(m.path(3), 'Archive/By Extension/EXT MD/One.MD');
  assert.equal(m.path(9), 'Documents/Subfolder/Report.PDF');
  m.undo();
  assert.equal(m.path(3), 'Archive/One.MD');
  m.undo();
  assert.equal(m.path(3), 'Documents/One.MD');
});

test('can group 1000 folders without touching the captured tree', () => {
  const rows = [row(0, null, 'Large', 'folder')];
  for (let index = 1; index <= 1000; index++) {
    rows.push(row(index * 2 - 1, 0, 'Folder ' + index, 'folder'));
    rows.push(row(index * 2, index * 2 - 1, 'Note ' + index + '.md'));
  }
  const m = new Model(rows);
  assert.equal(m.group(0).changes.length, 1000);
  assert.equal(m.path(2000, m.actual), 'Folder 1000/Note 1000.md');
  assert.equal(m.path(2000), 'By Extension/EXT MD/Note 1000.md');
});
