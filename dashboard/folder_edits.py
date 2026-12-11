"""Preview and apply a single local filesystem operation, without replacement."""
from contextlib import contextmanager
import ctypes
from dataclasses import dataclass
from datetime import datetime, timezone
import errno
import json
import os
from pathlib import Path, PureWindowsPath
import secrets
import sys
import time

from dashboard.actions import select_target

TTL = 300
PROTECTED = {'.git', '.obsidian'}


def validate_name(name):
    if (not name or len(name) > 255 or name in {'.', '..'} or name != name.strip()
            or name.endswith('.') or any(c in '<>:"/\\|?*' or ord(c) < 32 for c in name)
            or PureWindowsPath(name).is_reserved() or name.casefold() in PROTECTED):
        raise ValueError('Enter one valid name, without separators, reserved names, or trailing dots or spaces.')


def stamp(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_ctime_ns, info.st_mtime_ns, info.st_size)


def no_replace(source, dest, fd=None):
    """Use a platform primitive that refuses a collision at the point of rename."""
    if sys.platform == 'win32':
        os.rename(source, dest)  # Windows raises FileExistsError without replacing.
    elif sys.platform.startswith('linux'):
        libc = ctypes.CDLL(None, use_errno=True)
        rename = getattr(libc, 'renameat2', None)
        if rename is None:
            raise ValueError('This system does not support a collision-safe rename.')
        rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        rename.restype = ctypes.c_int
        if rename(fd, os.fsencode(source.name), fd, os.fsencode(dest.name), 1):
            error = ctypes.get_errno()
            if error in {errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP}:
                raise ValueError('This filesystem does not support a collision-safe rename.')
            raise OSError(error, os.strerror(error), str(dest))
    else:
        raise ValueError('Collision-safe rename is available on Windows and supported Linux filesystems.')


def exists_no_follow(path):
    try:
        path.lstat()
        return True
    except FileNotFoundError:
        return False


@dataclass(frozen=True)
class Plan:
    root: Path
    action: str
    target: str
    kind: str
    name: str
    parent: Path
    source: Path | None
    destination: Path
    parent_stamp: tuple
    source_stamp: tuple | None

    def describe(self):
        return dict(action=self.action, root=str(self.root), parent=str(self.parent),
                    source=str(self.source) if self.source else None, destination=str(self.destination),
                    warning=('Renaming outside Obsidian may leave links pointing to the old path. '
                             'This tool does not rewrite links.' if self.source else
                             'Creates one empty folder. Existing files and folders are not changed.'))


def plan_edit(root, action, target, kind, name):
    validate_name(name)
    if action not in {'create', 'rename'} or kind not in {'folder', 'file'}:
        raise ValueError('Choose Create Folder or Rename on a tree entry.')
    if action == 'create' and kind != 'folder':
        raise ValueError('Choose the parent folder for the new folder.')
    if action == 'rename' and not (sys.platform == 'win32' or sys.platform.startswith('linux')):
        raise ValueError('Collision-safe rename is available on Windows and supported Linux filesystems.')
    selected = select_target(root, target, directory=kind == 'folder')
    if any(part.casefold() in PROTECTED for part in selected.parts):
        raise ValueError('The dashboard does not edit .obsidian or .git folders or their contents.')
    if action == 'rename':
        if selected == root:
            raise ValueError('The top folder cannot be renamed from its own capture.')
        if name.casefold() == selected.name.casefold():
            raise ValueError('Choose a different name. Case-only renames are not supported.')
    source = selected if action == 'rename' else None
    parent = selected.parent if source else selected
    dest = parent / name
    if exists_no_follow(dest):
        raise ValueError('That name already exists here. Nothing will be overwritten.')
    return Plan(root, action, target, kind, name, parent, source, dest,
                stamp(parent.stat()), stamp(source.lstat()) if source else None)


@contextmanager
def parent_directory(plan):
    if not sys.platform.startswith('linux'):
        yield None
        return
    flags = os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(plan.parent.anchor, flags)
    try:
        for part in plan.parent.parts[1:]:
            next_fd = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        if stamp(os.fstat(fd)) != plan.parent_stamp:
            raise ValueError('The parent folder changed. Create a new preview.')
        if plan.source and stamp(os.stat(plan.source.name, dir_fd=fd, follow_symlinks=False)) != plan.source_stamp:
            raise ValueError('The source changed. Create a new preview.')
        yield fd
    finally:
        os.close(fd)


def write_json(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=True, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


class FolderEdits:
    """One short-lived preview. Issuing another preview invalidates the old one."""
    def __init__(self):
        self.pending = None

    def preview(self, root, action, target, kind, name):
        self.pending = None
        plan = plan_edit(root, action, target, kind, name)
        key = secrets.token_urlsafe(24)
        self.pending = key, time.monotonic() + TTL, plan
        return dict(id=key, expires_in=TTL, **plan.describe())

    def apply(self, root, key, data):
        pending = self.pending
        if not pending or pending[0] != key:
            raise ValueError('This preview is no longer available. Create a new preview.')
        self.pending = None
        _, deadline, plan = pending
        if time.monotonic() > deadline or plan.root != root:
            raise ValueError('This preview expired or the root changed. Create a new preview.')
        try:
            latest = plan_edit(root, plan.action, plan.target, plan.kind, plan.name)
        except (ValueError, OSError) as error:
            raise ValueError(f'The preview is stale. Nothing was changed. {error}') from None
        if latest != plan:
            raise ValueError('The source or parent changed. Nothing was changed. Create a new preview.')
        if data.resolve() != data or data.is_relative_to(root) or root.is_relative_to(data):
            raise ValueError('The receipt directory must be separate from the selected folder.')

        # Save the intent before changing anything. If interrupted after the
        # operation, the intent remains and an outcome must not be assumed.
        directory = data / ('edit-' + key)
        directory.mkdir(parents=True)
        intent = dict(id=key, time=datetime.now(timezone.utc).isoformat(), **plan.describe())
        write_json(directory / 'intent.json', intent)
        result = dict(intent, status='Failed', recovery=None)
        try:
            with parent_directory(plan) as fd:
                if plan.action == 'create':
                    if fd is None:
                        plan.destination.mkdir()
                    else:
                        os.mkdir(plan.destination.name, dir_fd=fd)
                else:
                    no_replace(plan.source, plan.destination, fd)
        except FileExistsError:
            result['summary'] = 'That name now exists. Nothing was overwritten.'
        except (OSError, ValueError) as error:
            result['summary'] = f'No change was applied. {error}'
        else:
            result['status'] = 'Completed'
            result['summary'] = 'Folder created.' if plan.action == 'create' else 'Item renamed.'
            result['recovery'] = (
                'To reverse this rename, preview a rename back to the original name. Check Obsidian links as needed.'
                if plan.source else 'To remove this new folder, first confirm it is empty in your file manager.')
        receipt = directory / 'receipt.json'
        try:
            write_json(receipt, result)
        except OSError:
            result['summary'] += ' The final receipt could not be saved. Review the recorded intent.'
            receipt = directory / 'intent.json'
        return dict(result, receipt=str(receipt))
