"""Explicit, read-only capabilities. No scripts are discovered or executed."""
import hashlib
import json
import re
import stat
from dataclasses import dataclass
from pathlib import Path

import yaml

from tools import folder_snapshot


def checked_path(path, *, directory):
    """Check each component before following it, including Windows reparse points."""
    if not path.is_absolute() or '..' in path.parts:
        raise ValueError('Use an absolute vault path or a target relative to the vault, without "..".')
    if path.drive.startswith(('\\\\?\\', '\\\\.\\')):
        raise ValueError('Use an ordinary drive or UNC share path.')
    current = Path(path.anchor)
    parts = [current, *[current.joinpath(*path.parts[1:i]) for i in range(2, len(path.parts) + 1)]]
    for index, part in enumerate(parts):
        info = part.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Symbolic links, junctions and other reparse points are not permitted.')
        if index < len(parts) - 1 or directory:
            if not stat.S_ISDIR(info.st_mode):
                raise ValueError('Choose an existing folder.')
        elif not stat.S_ISREG(info.st_mode):
            raise ValueError('Choose a regular file.')
    return path.resolve(strict=True)


def select_target(root, value, *, directory):
    relative = Path(value or '.')
    if relative.anchor or '..' in relative.parts:
        raise ValueError('Enter a relative path inside the confirmed vault.')
    if any(':' in part for part in relative.parts):
        raise ValueError('Alternate streams and drive paths are not allowed.')
    target = checked_path(root / relative, directory=directory)
    if not target.is_relative_to(root):
        raise ValueError('The target must stay inside the confirmed vault.')
    return target


def snapshot(target, output):
    report = folder_snapshot.capture([target])
    (output / 'snapshot.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    (output / 'snapshot.html').write_text(folder_snapshot.render(report), encoding='utf-8')
    if not report['complete']:
        return 'Scan incomplete. Open the snapshot to see which paths could not be read.', 'snapshot.html', False
    root = report['roots'][0]
    return f"{root['files']:,} files · {root['folders']:,} folders · {root['bytes']:,} bytes", 'snapshot.html', True


def file_hash(target, output):
    # Same streaming SHA-256 as the legacy helper, via the standard library.
    with target.open('rb') as source:
        digest = hashlib.file_digest(source, 'sha256').hexdigest()
    return f'SHA-256\n{digest}', None, True


def markdown(target, output):
    if target.suffix.casefold() not in {'.md', '.markdown'}:
        raise ValueError('Choose a Markdown note (.md or .markdown).')
    with target.open('rb') as source:
        data = source.read(2_000_001)
    if len(data) > 2_000_000:
        raise ValueError('Markdown inspection supports notes up to 2 MB.')
    lines = data.decode('utf-8-sig').splitlines()
    front = 'Frontmatter: not present'
    valid = True
    if lines and lines[0].rstrip() == '---':
        end = next((i for i in range(1, len(lines)) if lines[i].rstrip() in ('---', '...')), None)
        if end is None:
            return 'Frontmatter: missing its closing delimiter. Headings were not inspected.', None, False
        try:
            node = yaml.compose('\n'.join(lines[1:end]), Loader=yaml.SafeLoader)
            if node is not None and not isinstance(node, yaml.MappingNode):
                front, valid = 'Frontmatter: expected a YAML mapping', False
            else:
                front = 'Frontmatter: present and parsed'
        except yaml.YAMLError as error:
            mark = getattr(error, 'problem_mark', None)
            front = f'Frontmatter: invalid YAML (note line {mark.line + 2})' if mark else 'Frontmatter: invalid YAML'
            valid = False
        except RecursionError:
            front, valid = 'Frontmatter: nested too deeply', False
        lines = lines[end + 1:]
    headings, fence, previous = [], None, None
    for line in lines:
        block = re.match(r'^ {0,3}(`{3,}|~{3,})(.*)$', line)
        if fence:
            if block and block[1][0] == fence[0] and len(block[1]) >= len(fence) and not block[2].strip():
                fence = None
            continue
        if block:
            fence, previous = block[1], None
            continue
        atx = re.match(r'^ {0,3}(#{1,6})(?:[ \t]+(.*)|$)', line)
        underline = re.fullmatch(r' {0,3}(=+|-+)\s*', line)
        if atx:
            headings.append((len(atx[1]), re.sub(r'[ \t]+#+\s*$', '', atx[2] or '').strip()))
            previous = None
        elif underline and previous:
            headings.append((1 if underline[1][0] == '=' else 2, previous))
            previous = None
        else:
            previous = line.strip() if line.strip() and not re.match(r'^( {4}|\t| {0,3}(?:[-+*>]|\d+[.)])\s)', line) else None
    display = '\n'.join(f'H{level}  {title[:200]}' for level, title in headings[:100]) or 'No headings found.'
    return f'{front}\n\nHeadings ({len(headings)}):\n{display}' + ('\n… first 100 shown' if len(headings) > 100 else ''), None, valid


@dataclass(frozen=True)
class Action:
    id: str
    label: str
    group: str
    description: str
    tags: str
    state: str = 'Read-only'
    target: str = ''
    handler: object = None


CATALOG = (
    Action('snapshot', 'Folder Snapshot', 'Folder Actions', 'Map folders, file counts, sizes and excluded boundaries without reading file contents.', 'inventory size tree vault health', target='folder', handler=snapshot),
    Action('sha256', 'File SHA-256', 'File Actions', 'Fingerprint one file to verify its contents or compare copies.', 'hash checksum digest', target='file', handler=file_hash),
    Action('markdown', 'Inspect Markdown', 'Markdown Actions', 'List headings and check whether a note has valid YAML frontmatter.', 'note inspect headings yaml metadata', target='note', handler=markdown),
    Action('compare', 'Compare Snapshots', 'Health & Inventory', 'See what changed between two saved inventories.', 'folder diff', 'Planned'),
    Action('split', 'Split by Heading', 'Markdown Actions', 'Preview where a long note could be split into smaller notes.', 'split note', 'Planned'),
    Action('links', 'Audit Wikilinks', 'Obsidian Links & Metadata', 'Identify unresolved and ambiguous note links.', 'orphans tags backlinks', 'Planned'),
    Action('rename', 'Bulk Rename', 'File Actions', 'Preview a naming pattern across several files. Single-item rename is in Folder Structure.', 'move batch', 'Planned'),
    Action('convert', 'Convert to Markdown', 'Conversion', 'Evaluate imported PDF and HTML conversion tools on disposable fixtures.', 'pdf html', 'Needs review'),
)
REGISTRY = {action.id: action for action in CATALOG if action.state == 'Read-only' and action.handler}
