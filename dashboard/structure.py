"""Render a navigable, offline copy of the same read-only snapshot."""
import csv
from html import escape
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PURPOSES = (REPO / 'legacy_source/Codex-Powershell_GUI/Reusable_Tools_From_Theophysics'
            / 'Metadata_Tags_and_Names/01_ENGINE/folder_structure.csv')
DESCRIPTIONS = {
    'README.md': 'Project overview and setup instructions.',
    'docs': 'Design notes, specifications, and smoke tests.',
    'dashboard': 'Local dashboard application.',
    'tools': 'Standalone command-line tools.',
    'tests': 'Automated checks and fixtures.',
    'legacy_source': 'Imported reference tools, not enabled actions.',
    'START_OBS_DASHBOARD.bat': 'Starts the local Obsidian dashboard.',
    'FOLDER_SNAPSHOT.bat': 'Generates a standalone folder snapshot.',
}
FILE_TYPES = {
    '.md': 'Markdown note', '.markdown': 'Markdown note', '.pdf': 'PDF document',
    '.py': 'Python source', '.csv': 'CSV table', '.json': 'JSON data',
    '.bat': 'Windows batch launcher', '.cmd': 'Windows command script',
    '.txt': 'Text file', '.html': 'HTML page', '.png': 'PNG image',
}
# Other types still link to their containing folders. Never offer a direct
# shortcut to an arbitrary script, shell link, or executable in the saved page.
DIRECT_FILE_LINKS = {'.md', '.markdown', '.txt', '.pdf', '.csv', '.json', '.png',
                     '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.wav', '.mp3', '.mp4'}
WEB = REPO / 'dashboard/web'


def purpose_map():
    with PURPOSES.open(encoding='utf-8-sig', newline='') as source:
        return {row['Folder'].strip().casefold(): row['Purpose'].strip() for row in csv.DictReader(source)
                if row.get('Folder') and row.get('Purpose')}


def render_structure(snapshot, settings=None):
    root = snapshot['roots'][0]
    base = Path(root['path'])
    purposes = purpose_map()
    # The map is keyed by relative paths. If a named parent was chosen directly,
    # retain its context without guessing from a folder's basename alone.
    offsets = (base.name.casefold() + '/', '') if base.name.casefold() in purposes else ('',)
    esc = lambda value: escape(str(value), quote=True)
    project = base == REPO
    settings = settings or {}
    notes = settings.get('descriptions', {})
    pins = settings.get('quick_links', [])
    if (not isinstance(notes, dict) or not all(isinstance(x, str) and len(x) <= 1000 for x in notes.values())
            or not isinstance(pins, list) or len(pins) > 20 or not all(isinstance(x, str) for x in pins)):
        raise ValueError('Folder Structure settings need a descriptions object and up to 20 quick_links paths.')
    quick_candidates = {}
    count = 0

    def description(node, rel):
        key = rel.as_posix()
        if node['kind'] != 'boundary' and notes.get(key):
            return notes[key]
        if key == '.' and base.name.casefold() in purposes:
            return purposes[base.name.casefold()]
        for prefix in offsets:
            if node['kind'] == 'folder' and (prefix + key.casefold()) in purposes:
                return purposes[prefix + key.casefold()]
        if project and key in DESCRIPTIONS:
            return DESCRIPTIONS[key]
        if node['kind'] == 'folder':
            return 'Top folder for this capture.' if key == '.' else 'No purpose description yet.'
        if node['kind'] == 'boundary':
            return node['reason']
        ext = rel.suffix.lower()
        return FILE_TYPES.get(ext, (ext[1:].upper() + ' file') if ext else 'File without an extension')

    def link(path, *, directory, relative=None, launcher=False):
        is_runnable = not directory and (path.suffix.lower() not in DIRECT_FILE_LINKS or launcher)
        dest = path.parent if is_runnable else path
        label = 'Open containing folder' if is_runnable else ('Open folder' if directory else 'Open file')
        attrs = (' data-launcher="1"' if launcher else
                 f' data-relative="{esc(relative)}" data-kind="{"folder" if directory else "file"}"')
        return f'<a href="{esc(dest.as_uri())}"{attrs}>{label}</a>'

    def entry(node):
        nonlocal count
        count += 1
        path = Path(node['path'])
        rel = path.relative_to(base)
        kind = node['kind']
        desc = description(node, rel)
        if kind in {'file', 'folder'} and not node.get('excluded'):
            if rel.as_posix() in pins:
                quick_candidates[rel.as_posix()] = (path, kind == 'folder', rel.as_posix(), node['name'], desc, False)
        name = esc(node['name'])
        subtitle = f'<span class="entry-desc">{esc(desc)}</span>'
        errors = ''.join(f'<p class="tree-error">{esc(error["error"])}</p>' for error in node.get('errors', ()))
        heading = f'<strong>{name}</strong>{subtitle}'
        if kind == 'folder':
            badges = (' · hidden name' if node['hidden'] else '') + (' · excluded contents' if node['excluded'] else '')
            meta = f'<small>{node["files"]:,} files · {node["folders"]:,} folders · {node["bytes"]:,} bytes{badges}</small>'
            children = ''.join(entry(child) for child in node['children'])
            disabled = ' data-no-edit' if node['excluded'] or any(part.casefold() in {'.git', '.obsidian'} for part in path.parts) else ''
            return (f'<li data-entry{disabled}><details{" open" if rel == Path(".") else ""}>'
                    f'<summary data-match>{heading}{meta}</summary>'
                    f'<div class="entry-links">{link(path, directory=True, relative=rel.as_posix())}'
                    f'<span class="entry-path">{esc(path)}</span></div>'
                    f'{errors}<ul>{children}</ul></details></li>')
        if kind == 'boundary':
            return f'<li data-entry><div data-match>{heading}<small>Boundary · no link</small></div></li>'
        disabled = ' data-no-edit' if any(part.casefold() in {'.git', '.obsidian'} for part in path.parts) else ''
        return (f'<li data-entry{disabled}><div data-match>{heading}<small>{node["bytes"]:,} bytes</small></div>'
                f'<div class="entry-links">{link(path, directory=False, relative=rel.as_posix())}'
                f'<span class="entry-path">{esc(path)}</span></div></li>')

    quick = [(base, True, '.', root['name'], 'Top folder for this capture.', False)] if root['kind'] == 'folder' else []
    launcher = REPO / 'START_OBS_DASHBOARD.bat'
    if launcher.is_file():
        quick.append((launcher, False, None, launcher.name, 'Dashboard launcher · reveal without running.', True))
    tree = entry(root)
    for pin in dict.fromkeys(pins):
        if pin != '.' and pin in quick_candidates:
            quick.append(quick_candidates[pin])
    missing_pins = [pin for pin in dict.fromkeys(pins) if pin not in quick_candidates]
    missing_markup = ('<p>Quick Links not found in this capture: ' + esc(', '.join(missing_pins)) + '</p>'
                      if missing_pins else '')
    folders = [node for node in root.get('children', []) if node['kind'] == 'folder' and not node['excluded'] and not node['hidden']]
    folders.sort(key=lambda node: (0 if node['name'].casefold() in {'docs', 'notes', 'projects', 'tools', 'dashboard', 'shared'}
                                  or node['name'].casefold() in purposes else 1, node['name'].casefold()))
    for node in (folders[:5] if not pins else []):
        path = Path(node['path'])
        rel = path.relative_to(base)
        quick.append((path, True, rel.as_posix(), node['name'], description(node, rel), False))
    shortcuts = ''.join(f'<li><strong>{esc(name)}</strong><span class="entry-desc">{esc(desc)}</span>'
                        f'{link(path, directory=directory, relative=rel, launcher=is_launcher)}<span class="entry-path quick-path">{esc(path)}</span></li>'
                        for path, directory, rel, name, desc, is_launcher in quick)
    status = 'Capture complete' if snapshot['complete'] and root['kind'] == 'folder' else 'Incomplete capture · review scan errors'
    markup = f'''<article id="structure-report">
<p class="capture-meta">{status} · {esc(snapshot["finished"])} · {count:,} entries</p>
<p class="entry-path">{esc(base)}</p>
<section class="quick-links"><h2>Quick Links</h2><ul>{shortcuts}</ul>{missing_markup}</section>
<section class="structure-tree"><h2>Browse the tree</h2>
<div class="tree-tools"><label>Search captured files and folders <input type="search" data-tree-search placeholder="Name, description, or relative path"></label>
<button type="button" data-expand>Expand all</button><button type="button" data-collapse>Collapse all</button></div>
<p data-tree-status role="status"></p>
<ul data-tree>{tree}</ul></section></article>'''
    return f'''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Folder Structure</title><style>{(WEB / 'structure.css').read_text(encoding='utf-8')}</style>
<body class="offline"><main class="structure-page"><h1>Folder Structure</h1>
<p>Saved local inventory. Links point to the original locations on this computer and may stop working if files move.
If your browser blocks a local link, copy the displayed path into your file manager. This is not a backup.</p>
{markup}</main><script>{(WEB / 'tree.js').read_text(encoding='utf-8')}</script></body></html>'''
