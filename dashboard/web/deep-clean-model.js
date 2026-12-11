'use strict';

// A session-only model: identity stays stable when a subtree changes parent.
class DeepCleanModel {
  constructor(entries) {
    this.actual = new Map(entries.map(row => [row.id, Object.freeze({...row, errors: Object.freeze([...row.errors])})]));
    this.nextId = entries.length;
    this.sandbox = new Map(this.actual);
    this.steps = [];
  }

  path(id, rows = this.sandbox) {
    const parts = [];
    while (id !== null && id !== 0) {
      const row = rows.get(id);
      parts.push(row.name);
      id = row.parent;
    }
    return parts.reverse().join('/') || '.';
  }

  index(rows = this.sandbox) {
    const children = new Map();
    for (const row of rows.values()) {
      if (!children.has(row.parent)) children.set(row.parent, []);
      children.get(row.parent).push(row);
    }
    return children;
  }

  blocked(row) {
    return row.kind === 'boundary' || row.excluded || row.errors.length > 0;
  }

  accessible(id) {
    let row = this.sandbox.get(id);
    if (!row) return false;
    while (row) {
      if (this.blocked(row)) return false;
      row = this.sandbox.get(row.parent);
    }
    return true;
  }

  descendants(id, opportunities, children) {
    const stack = [...(children.get(id) || [])];
    while (stack.length) {
      const row = stack.pop();
      opportunities.push(row);
      for (const child of children.get(row.id) || []) stack.push(child);
    }
  }

  key(name) {
    // Flag common Windows-equivalent names conservatively on all platforms.
    return name.normalize('NFC').replace(/[. ]+$/, '').toUpperCase();
  }

  move(sourceId, destinationId) {
    const source = this.sandbox.get(sourceId);
    const destination = this.sandbox.get(destinationId);
    if (!source || !sourceId || !this.accessible(sourceId)) throw Error('Pick a captured file or folder to move.');
    if (destination?.kind !== 'folder' || !this.accessible(destinationId)) throw Error('Pick an accessible destination folder.');
    if (source.parent === destinationId) throw Error('That item is already in this folder.');
    for (let row = destination; row; row = this.sandbox.get(row.parent)) {
      if (row.id === sourceId) throw Error('A folder cannot move into itself or one of its descendants.');
    }
    const children = this.index();
    if ((children.get(destinationId) || []).some(row => this.key(row.name) === this.key(source.name))) {
      throw Error('A matching name already exists at the destination. Nothing was staged.');
    }
    if (source.kind === 'folder') {
      const descendants = [];
      this.descendants(sourceId, descendants, children);
      if (descendants.some(row => this.blocked(row))) {
        throw Error('This folder contains an excluded, linked, or unreadable entry. Move its known items individually.');
      }
    }
    const before = this.path(sourceId);
    this.sandbox.set(sourceId, {...source, parent: destinationId});
    return this.record('Manual move', [{id: sourceId, from: before, to: this.path(sourceId),
      oldParent: source.parent}], [], [], []);
  }

  extension(name) {
    // A leading dot is not an extension by itself. Final suffix wins.
    const index = name.lastIndexOf('.');
    return index > 0 && index < name.length - 1 ? name.slice(index).toLowerCase() : '';
  }

  group(scopeId) {
    const scope = this.sandbox.get(scopeId);
    if (scope?.kind !== 'folder' || !this.accessible(scopeId)) throw Error('Pick an accessible folder to group.');
    const children = this.index();
    const groupName = 'By Extension';
    if ((children.get(scopeId) || []).some(row => this.key(row.name) === this.key(groupName))) {
      throw Error('A “By Extension” folder already exists here. Choose another scope or undo the earlier grouping.');
    }
    const queue = [...(children.get(scopeId) || [])];
    const buckets = new Map(), blocked = [], conflicts = [];
    while (queue.length) {
      const row = queue.pop();
      if (this.blocked(row)) {
        blocked.push(this.path(row.id));
      } else if (row.kind === 'folder') {
        for (const child of children.get(row.id) || []) queue.push(child);
      } else if (row.kind === 'file') {
        const ext = this.extension(row.name);
        if (!buckets.has(ext)) buckets.set(ext, new Map());
        const names = buckets.get(ext), key = this.key(row.name);
        if (!names.has(key)) names.set(key, []);
        names.get(key).push(row);
      }
    }
    const staged = [];
    for (const [ext, names] of [...buckets].sort(([a], [b]) => a.localeCompare(b))) {
      const files = [];
      for (const matches of names.values()) {
        if (matches.length === 1) files.push(matches[0]);
        else for (const row of matches) conflicts.push(this.path(row.id));
      }
      if (files.length) staged.push([ext, files]);
    }
    if (!staged.length) return this.record('Group by extension', [], [], conflicts, blocked, false);

    const created = [], changes = [], bucketNames = new Set();
    const addFolder = (parent, name) => {
      const id = this.nextId++;
      this.sandbox.set(id, {id, parent, name, kind: 'folder', virtual: true, errors: []});
      created.push(id);
      return id;
    };
    const output = addFolder(scopeId, groupName);
    for (const [ext, files] of staged) {
      // Keep odd extensions legal as virtual Windows directory names.
      const label = ext ? ('EXT ' + (ext.slice(1).toUpperCase().replace(/[^A-Z0-9_-]/g, '_').slice(0, 44) || 'OTHER')) : 'No Extension';
      let name = label, suffix = 2;
      while (bucketNames.has(this.key(name))) name = label + ' (' + suffix++ + ')';
      bucketNames.add(this.key(name));
      const bucket = addFolder(output, name);
      for (const file of files) {
        const from = this.path(file.id);
        this.sandbox.set(file.id, {...file, parent: bucket});
        changes.push({id: file.id, from, to: this.path(file.id), oldParent: file.parent});
      }
    }
    return this.record('Group by extension', changes, created, conflicts, blocked);
  }

  record(label, changes, created, conflicts, blocked, remember = true) {
    const step = {label, changes, created, conflicts, blocked};
    if (remember) this.steps.push(step);
    return step;
  }

  undo() {
    const step = this.steps.pop();
    if (!step) return null;
    for (const change of step.changes) {
      const row = this.sandbox.get(change.id);
      this.sandbox.set(row.id, {...row, parent: change.oldParent});
    }
    step.created.forEach(id => this.sandbox.delete(id));
    return step;
  }

  reset() {
    this.sandbox = new Map(this.actual);
    this.steps = [];
  }
}

if (typeof module !== 'undefined') module.exports = DeepCleanModel;
