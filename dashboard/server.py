"""One loopback-only dashboard service and session-scoped vault approval."""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
from urllib.parse import urlsplit
import uuid
import webbrowser

from dashboard.actions import CATALOG, REGISTRY, checked_path, select_target
from dashboard.structure import REPO, render_structure
from dashboard.folder_edits import FolderEdits
from dashboard.deep_clean import capture_tree
from tools import folder_snapshot

WEB = Path(__file__).with_name('web')
ASSETS = {'/': ('index.html', 'text/html'), '/app.js': ('app.js', 'text/javascript'),
          '/style.css': ('style.css', 'text/css')}
ASSETS.update({'/folder-structure': ('folder-structure.html', 'text/html'),
               '/structure.css': ('structure.css', 'text/css'),
               '/structure-page.js': ('structure-page.js', 'text/javascript'),
               '/tree.js': ('tree.js', 'text/javascript')})
ASSETS.update({'/deep-clean': ('deep-clean.html', 'text/html'),
               '/deep-clean.css': ('deep-clean.css', 'text/css'),
               '/deep-clean-model.js': ('deep-clean-model.js', 'text/javascript'),
               '/deep-clean.js': ('deep-clean.js', 'text/javascript')})
REPORTS = {'snapshot.html', 'snapshot.json', 'result.txt', 'folder-structure.html'}


def message(error):
    if isinstance(error, FileNotFoundError):
        return 'The selected path no longer exists. Check the path and try again.'
    if isinstance(error, PermissionError):
        return 'Permission denied. Choose a path you can read and check the dashboard data directory.'
    if isinstance(error, UnicodeError):
        return 'This note is not valid UTF-8.'
    if isinstance(error, ValueError):
        return str(error)
    return 'The dashboard could not read the input or save its report. Check access and free space.'


class Dashboard:
    def __init__(self, data, suggested=''):
        self.data = data.resolve()
        self.suggested = suggested
        self.root = self.identity = None
        self.edits = FolderEdits()

    def approve(self, value):
        path = Path(value)
        if not value or any(':' in part for part in path.parts[1:]):
            raise ValueError('Enter an ordinary absolute vault folder path.')
        root = checked_path(path, directory=True)
        if self.data.is_relative_to(root) or root.is_relative_to(self.data):
            raise ValueError('Choose a vault separate from the dashboard data directory.')
        self.edits.pending = None
        self.identity = self.root_identity(root)
        self.root = root
        return str(root)

    @staticmethod
    def root_identity(root):
        stat = root.stat()
        return stat.st_dev, stat.st_ino

    def history(self):
        rows = []
        if self.data.is_dir():
            for path in self.data.glob('*/job.json'):
                try:
                    rows.append(json.loads(path.read_text(encoding='utf-8')))
                except (OSError, ValueError):
                    continue
        return sorted(rows, key=lambda x: x['time'], reverse=True)[:10]

    def confirmed_root(self):
        if not self.root:
            raise ValueError('Confirm a vault before running an action.')
        root = checked_path(self.root, directory=True)
        if root != self.root or self.root_identity(root) != self.identity:
            raise ValueError('The vault folder changed. Confirm it again before running an action.')
        return root

    def reveal(self, target, kind):
        if kind == 'launcher' and target == '':
            # This single fixed shortcut opens its directory, never the batch file.
            folder = checked_path(REPO / 'START_OBS_DASHBOARD.bat', directory=False).parent
        elif kind in {'file', 'folder'}:
            root = self.confirmed_root()
            selected = select_target(root, target, directory=kind == 'folder')
            folder = selected if kind == 'folder' else selected.parent
        else:
            raise ValueError('Choose a folder or file from the captured tree.')
        open_directory(folder)

    def run(self, action_id, value, *, structure=False):
        action = REGISTRY.get(action_id)
        if not action:
            raise ValueError('That action is not available. Choose a Read-only action.')
        if not self.root:
            raise ValueError('Confirm a vault before running an action.')
        if not value.strip() and action.target != 'folder':
            raise ValueError('Enter a file path relative to the confirmed vault.')
        root = self.confirmed_root()
        # Refuse a relocated data directory before any job storage is created.
        if self.data.resolve() != self.data or self.data.is_relative_to(root):
            raise ValueError('The dashboard data directory moved or overlaps the vault.')
        self.data.mkdir(parents=True, exist_ok=True)
        job_id = uuid.uuid4().hex
        output = self.data / job_id
        output.mkdir()
        row = dict(id=job_id, action="Folder Structure" if structure else action.label, action_id=action_id, vault=str(root),
                   target=str(root / (value or '.')), time=datetime.now(timezone.utc).isoformat(),
                   status='Failed', report=None, report_path=None)
        try:
            target = select_target(root, value, directory=action.target == 'folder')
            row['target'] = str(target)
            if structure:
                captured = folder_snapshot.capture([target])
                report = 'folder-structure.html'
                settings = {}
                config = self.data / 'folder-structure-settings.json'
                if config.exists():
                    try:
                        doc = json.loads(checked_path(config, directory=False).read_text(encoding='utf-8-sig'))
                        settings = doc.get(str(target), {})
                        if not isinstance(settings, dict):
                            raise ValueError
                    except (ValueError, AttributeError):
                        raise ValueError('Check folder-structure-settings.json for invalid JSON or root settings.') from None
                (output / report).write_text(render_structure(captured, settings), encoding='utf-8')
                ok = captured['complete'] and captured['roots'][0]['kind'] == 'folder'
                summary = ('Folder structure is ready to browse.' if ok else
                           'Capture incomplete. Open Folder Structure to see the recorded errors.')
            else:
                summary, report, ok = action.handler(target, output)
            if not report:
                report = 'result.txt'
                (output / report).write_text(summary + '\n', encoding='utf-8')
            row.update(summary=summary, report=report, report_path=str(output / report),
                       status='Completed' if ok else 'Failed')
        except (OSError, ValueError, RuntimeError) as error:
            row['summary'] = message(error)
        (output / 'job.json').write_text(json.dumps(row), encoding='utf-8')
        return row



def open_directory(folder):
    """Use a fixed OS file-manager mechanism, never a user-supplied command."""
    if sys.platform == 'win32':
        os.startfile(str(folder), 'explore')
    else:
        command = '/usr/bin/open' if sys.platform == 'darwin' else '/usr/bin/xdg-open'
        subprocess.Popen([command, str(folder)], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def log_message(self, *args):
        pass

    def reply(self, code, body, kind='application/json'):
        self.send_response(code)
        self.send_header('Content-Type', kind + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, code, data):
        self.reply(code, json.dumps(data).encode())

    def guard(self, *, private=False, post=False):
        if self.headers.get_all('Host') != [self.server.authority]:
            self.send_json(403, {'error': 'Open the dashboard using its local launcher URL.'})
            return False
        origin = self.headers.get_all('Origin')
        if (post or origin) and origin != [self.server.origin]:
            self.send_json(403, {'error': 'This request did not come from the local dashboard.'})
            return False
        token = self.headers.get('X-Dashboard-Token', '')
        if private and not secrets.compare_digest(token.encode(), self.server.token.encode()):
            self.send_json(403, {'error': 'This dashboard session expired. Reopen the launcher URL.'})
            return False
        return True

    def do_GET(self):
        path = urlsplit(self.path).path
        if not self.guard(private=path not in ASSETS):
            return
        app = self.server.app
        if path in ASSETS:
            name, kind = ASSETS[path]
            self.reply(200, (WEB / name).read_bytes(), kind)
        elif path == '/api/state':
            self.send_json(200, dict(root=str(app.root) if app.root else '', suggested=app.suggested,
                                     actions=[{k: v for k, v in asdict(a).items() if k != 'handler'} for a in CATALOG],
                                     history=app.history()))
        elif (match := re.fullmatch(r'/api/report/([a-f0-9]{32})/([a-z.-]+)', path)) and match[2] in REPORTS:
            try:
                file = checked_path(app.data / match[1] / match[2], directory=False)
                self.reply(200, file.read_bytes(), 'application/octet-stream')
            except (OSError, ValueError):
                self.send_json(404, {'error': 'The saved report could not be found.'})
        else:
            self.send_json(404, {'error': 'That dashboard route does not exist.'})

    def do_POST(self):
        if not self.guard(private=True, post=True):
            return
        try:
            if self.headers.get_content_type() != 'application/json':
                raise ValueError('Expected a JSON request.')
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 32768:
                raise ValueError('Invalid request size.')
            body = json.loads(self.rfile.read(size))
            fields = {'/api/vault': {'path'}, '/api/run': {'action', 'target', 'vault'},
                      '/api/structure': {'vault'}, '/api/deep-clean': {'vault'}, '/api/reveal': {'vault', 'target', 'kind'},
                      '/api/edit-preview': {'vault', 'action', 'target', 'kind', 'name'},
                      '/api/edit-apply': {'vault', 'preview'}}.get(self.path)
            if not isinstance(body, dict) or body.keys() != fields or not all(
                isinstance(v, str) and '\x00' not in v and len(v) <= 4096 for v in body.values()
            ):
                raise ValueError('Choose a dashboard action and enter its required path.')
            if self.path == '/api/vault':
                self.send_json(200, {'root': self.server.app.approve(body['path'])})
            else:
                if body['vault'] != str(self.server.app.root):
                    raise ValueError('The confirmed vault changed. Reload before inspecting.')
                if self.path == '/api/structure':
                    self.send_json(200, self.server.app.run('snapshot', '', structure=True))
                elif self.path == '/api/deep-clean':
                    self.send_json(200, capture_tree(self.server.app.confirmed_root()))
                elif self.path == '/api/edit-preview':
                    app = self.server.app
                    root = app.confirmed_root()
                    self.send_json(200, app.edits.preview(root, body['action'], body['target'],
                                                         body['kind'], body['name']))
                elif self.path == '/api/edit-apply':
                    app = self.server.app
                    self.send_json(200, app.edits.apply(app.confirmed_root(), body['preview'], app.data))
                elif self.path == '/api/reveal':
                    self.server.app.reveal(body['target'], body['kind'])
                    self.send_json(200, {'status': 'Requested the system file manager.'})
                else:
                    self.send_json(200, self.server.app.run(body['action'], body['target']))
        except json.JSONDecodeError:
            self.send_json(400, {'error': 'The dashboard sent an unreadable request.'})
        except (OSError, ValueError) as error:
            self.send_json(400, {'error': message(error)})


def create_server(app, port=0):
    server = HTTPServer(('127.0.0.1', port), Handler)
    server.app = app
    server.token = secrets.token_urlsafe(32)
    server.authority = f'127.0.0.1:{server.server_port}'
    server.origin = 'http://' + server.authority
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vault', default=os.environ.get('OBS_DASHBOARD_SUGGESTED_VAULT', ''),
                        help='Prefill a path without approving or scanning it')
    parser.add_argument('--no-open', action='store_true')
    default = Path(os.environ.get('LOCALAPPDATA') or Path.home() / '.local' / 'share')
    parser.add_argument('--data-dir', type=Path, default=default / 'ObsidianVaultDashboard' / 'jobs')
    args = parser.parse_args()
    with create_server(Dashboard(args.data_dir, args.vault)) as server:
        url = f'{server.origin}/#{server.token}'
        print(f'Obsidian Vault Dashboard\n{url}\nPress Ctrl+C to stop.', flush=True)
        if not args.no_open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
