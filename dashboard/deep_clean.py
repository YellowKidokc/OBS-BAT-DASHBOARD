"""Metadata-only snapshot adapter. Deep Clean does not persist jobs or plans."""
from tools import folder_snapshot


def capture_tree(root):
    capture = folder_snapshot.capture([root])
    pending = [(capture['roots'][0], None)]
    entries = []
    while pending:
        node, parent = pending.pop()
        identifier = len(entries)
        kind = node['kind']
        errors = [item['error'] for item in node.get('errors', [])]
        entries.append(dict(id=identifier, parent=parent, name=node['name'], kind=kind,
                            hidden=node.get('hidden', node['name'].startswith('.')),
                            excluded=node.get('excluded', False), reason=node.get('reason'),
                            errors=errors, bytes=node.get('bytes') if kind == 'file' else None))
        pending.extend((child, identifier) for child in reversed(node.get('children', [])))
    return dict(root=str(root), captured=capture['finished'],
                complete=capture['complete'] and entries[0]['kind'] == 'folder', entries=entries)
