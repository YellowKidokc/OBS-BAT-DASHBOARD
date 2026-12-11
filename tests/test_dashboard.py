import hashlib
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from dashboard.actions import CATALOG, REGISTRY, markdown
from dashboard.server import Dashboard, create_server


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.root = self.base / 'Café Vault'
        (self.root / '.hidden').mkdir(parents=True)
        (self.root / 'Notes').mkdir()
        self.note = self.root / 'Notes' / 'Étude.md'
        self.note.write_text('---\ntitle: private-value\n---\n# Real heading\n```md\n# Not a heading\n```\n', encoding='utf-8')
        (self.root / '.hidden' / 'marker').write_bytes(b'abc')
        (self.root / 'Root note.md').write_bytes(b'# In the root')
        self.outside = self.base / 'outside'
        self.outside.mkdir()
        (self.outside / 'never-scan.md').write_bytes(b'outside data')
        self.app = Dashboard(self.base / 'jobs', str(self.root))

    def make_boundary(self):
        linked = self.root / 'pointer'
        if os.name == 'nt':
            result = subprocess.run(['cmd', '/c', 'mklink', '/J', str(linked), str(self.outside)],
                                    capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.addCleanup(linked.rmdir)
        else:
            linked.symlink_to(self.outside, target_is_directory=True)
        return linked

    def fingerprint(self):
        return {p.relative_to(self.root): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns)
                for p in (self.note, self.root / 'Root note.md', self.root / '.hidden' / 'marker')}

    def test_prefill_is_not_approval_and_only_read_only_actions_are_protocol_capabilities(self):
        self.assertEqual(set(REGISTRY), {'snapshot', 'sha256', 'markdown'})
        self.assertTrue(all(a.state == 'Read-only' for a in REGISTRY.values()))
        self.assertTrue(all(a.handler is None for a in CATALOG if a.id not in REGISTRY))
        with self.assertRaisesRegex(ValueError, 'Confirm'):
            self.app.run('snapshot', '')
        with self.assertRaisesRegex(ValueError, 'not available'):
            self.app.run('split', '')
        self.assertFalse(self.app.data.exists())

    def test_approved_scope_and_reparse_boundaries(self):
        linked = self.make_boundary()
        for folder in (linked, linked / 'nested', 'relative'):
            with self.assertRaises((ValueError, FileNotFoundError)):
                self.app.approve(str(folder))
        with self.assertRaisesRegex(ValueError, 'separate'):
            self.app.approve(str(self.base))
        self.app.approve(str(self.root))
        for target in ('../outside/never-scan.md', str(self.outside / 'never-scan.md'),
                       'pointer/never-scan.md', 'missing.md'):
            row = self.app.run('sha256', target)
            self.assertEqual(row['status'], 'Failed')
            self.assertIsNone(row['report'])
        self.assertEqual(len(self.app.history()), 4)

    def test_all_actions_leave_disposable_vault_unchanged(self):
        self.make_boundary()
        before = self.fingerprint()
        self.app.approve(str(self.root))
        report_row = self.app.run('snapshot', '')
        self.assertEqual(report_row['status'], 'Completed')
        report_path = Path(report_row['report_path'])
        self.assertTrue(report_path.is_relative_to(self.app.data))
        snapshot = json.loads(report_path.with_suffix('.json').read_text(encoding='utf-8'))
        root = snapshot['roots'][0]
        self.assertEqual(root['files'], 3)
        self.assertEqual(next(x['kind'] for x in root['children'] if x['name'] == 'pointer'), 'boundary')
        self.assertNotIn('never-scan.md', json.dumps(snapshot))
        self.assertNotIn('private-value', report_path.read_text(encoding='utf-8'))
        row = self.app.run('sha256', 'Notes/Étude.md')
        self.assertEqual(row['status'], 'Completed')
        self.assertIn(before[self.note.relative_to(self.root)][0], row['summary'])
        row = self.app.run('markdown', 'Notes/Étude.md')
        self.assertEqual(row['status'], 'Completed')
        self.assertIn('present and parsed', row['summary'])
        self.assertIn('Real heading', row['summary'])
        self.assertNotIn('Not a heading', row['summary'])
        self.assertNotIn('private-value', row['summary'])
        self.assertEqual(before, self.fingerprint())
        self.assertEqual(len(self.app.history()), 3)

    def test_folder_structure_export_has_deep_links_descriptions_and_safe_shortcuts(self):
        self.make_boundary()
        folder = self.root / 'GLOBAL_ANALYTICS' / 'metrics'
        folder.mkdir(parents=True)
        (folder / 'Launch Now.bat').write_bytes(b'not executed')
        before = self.fingerprint()
        self.app.approve(str(self.root))
        self.app.data.mkdir()
        settings = {str(self.root): {'quick_links': ['Notes/Étude.md', 'pointer', 'GLOBAL_ANALYTICS/metrics/Launch Now.bat'],
                                    'descriptions': {'Notes/Étude.md': 'Reading & <reference>'}}}
        (self.app.data / 'folder-structure-settings.json').write_text(json.dumps(settings), encoding='utf-8')
        row = self.app.run('snapshot', '', structure=True)
        self.assertEqual(row['status'], 'Completed')
        self.assertEqual(row['action'], 'Folder Structure')
        file = Path(row['report_path'])
        self.assertTrue(file.is_relative_to(self.app.data))
        report = file.read_text(encoding='utf-8')
        self.assertIn('<title>Folder Structure</title>', report)
        self.assertIn('Quick Links', report)
        self.assertIn('START_OBS_DASHBOARD.bat', report)
        self.assertIn('Quantitative measurements derived from vault contents', report)
        self.assertIn('Reading &amp; &lt;reference&gt;', report)
        self.assertIn(self.note.as_uri(), report)
        self.assertNotIn((folder / 'Launch Now.bat').as_uri(), report)
        self.assertIn(folder.as_uri(), report)
        self.assertIn('not found in this capture: pointer', report)
        self.assertNotIn('never-scan.md', report)
        self.assertNotIn('private-value', report)
        self.assertEqual(before, self.fingerprint())

    def test_structure_reveal_only_passes_approved_directories_to_file_manager(self):
        self.make_boundary()
        self.app.approve(str(self.root))
        with patch('dashboard.server.open_directory') as opened:
            self.app.reveal('Notes/Étude.md', 'file')
            opened.assert_called_once_with(self.note.parent)
            opened.reset_mock()
            for value in ('pointer/never-scan.md', '../outside/never-scan.md'):
                with self.assertRaises(ValueError):
                    self.app.reveal(value, 'file')
            with self.assertRaises(ValueError):
                self.app.reveal('anything', 'launcher')
            opened.assert_not_called()

    def test_deep_clean_scan_is_metadata_only_without_saving_a_job(self):
        from dashboard.deep_clean import capture_tree
        self.make_boundary()
        before = self.fingerprint()
        tree = capture_tree(self.root)
        self.assertTrue(tree['complete'])
        entries = tree['entries']
        self.assertEqual(entries[0]['parent'], None)
        by_name = {node['name']: node for node in entries}
        self.assertEqual(by_name['Étude.md']['parent'], by_name['Notes']['id'])
        self.assertTrue(by_name['.hidden']['hidden'])
        self.assertEqual(by_name['pointer']['kind'], 'boundary')
        self.assertNotIn('never-scan.md', by_name)
        self.assertNotIn('private-value', json.dumps(tree))
        self.assertEqual(before, self.fingerprint())
        self.assertFalse(self.app.data.exists())

    def test_markdown_status_and_frontmatter_parse_errors(self):
        for text, expected, valid in [
            ('Title\n=====\n', 'H1  Title', True),
            ('---\nkey: [broken\n---\n# After\n', 'invalid YAML', False),
            ('---\nkey: never-share\n', 'missing its closing delimiter', False),
            ('---\n- list\n---\n', 'expected a YAML mapping', False),
        ]:
            with self.subTest(expected=expected):
                self.note.write_text(text, encoding='utf-8')
                summary, _, ok = markdown(self.note, None)
                self.assertIn(expected, summary)
                self.assertEqual(ok, valid)
                self.assertNotIn('never-share', summary)

    def test_http_host_origin_token_and_typed_actions(self):
        with create_server(self.app) as server:
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                def post(path, body, **headers):
                    conn = HTTPConnection('127.0.0.1', server.server_port, timeout=3)
                    try:
                        conn.request('POST', path, json.dumps(body), {
                            'Content-Type': 'application/json', 'Origin': server.origin,
                            'Host': server.authority, 'X-Dashboard-Token': server.token, **headers,
                        })
                        response = conn.getresponse()
                        return response.status, json.loads(response.read())
                    finally:
                        conn.close()

                for headers in ({'Host': 'not-local.test'}, {'Origin': 'https://not-local.test'},
                                {'Origin': ''}, {'X-Dashboard-Token': 'wrong'}):
                    self.assertEqual(post('/api/vault', {'path': str(self.root)}, **headers)[0], 403)
                    self.assertIsNone(self.app.root)
                self.assertEqual(post('/api/vault', {'path': str(self.root)})[0], 200)
                body = {'action': 'snapshot', 'target': '', 'vault': str(self.root)}
                self.assertEqual(post('/api/run', dict(body, shell='unwanted'))[0], 400)
                self.assertEqual(post('/api/run', dict(body, action='convert'))[0], 400)
                self.assertEqual(post('/api/run', dict(body, vault='stale'))[0], 400)
                scan = {'vault': str(self.root)}
                self.assertEqual(post('/api/deep-clean', scan, Origin='https://other.test')[0], 403)
                self.assertEqual(post('/api/deep-clean', scan, **{'X-Dashboard-Token': 'wrong'})[0], 403)
                self.assertEqual(post('/api/deep-clean', {'vault': 'different'})[0], 400)
                self.assertTrue(post('/api/deep-clean', scan)[1]['entries'])
                self.assertEqual(post('/api/deep-clean-apply', scan)[0], 400)
                self.assertFalse(self.app.data.exists())
                self.assertEqual(post('/api/run', body)[1]['status'], 'Completed')
                self.assertEqual(post('/api/structure', {'vault': str(self.root)}, Origin='https://not-local.test')[0], 403)
                self.assertEqual(post('/api/structure', {'vault': 'stale'})[0], 400)
                _, exported = post('/api/structure', {'vault': str(self.root)})
                self.assertEqual(exported['report'], 'folder-structure.html')
                conn = HTTPConnection('127.0.0.1', server.server_port, timeout=3)
                try:
                    url = f'/api/report/{exported["id"]}/folder-structure.html'
                    conn.request('GET', url)
                    response = conn.getresponse()
                    self.assertEqual(response.status, 403)
                    response.read()
                    conn.request('GET', url, headers={'X-Dashboard-Token': server.token})
                    response = conn.getresponse()
                    self.assertEqual(response.status, 200)
                    self.assertIn(b'<title>Folder Structure</title>', response.read())
                finally:
                    conn.close()
                self.assertEqual(post('/api/reveal', {'vault': str(self.root), 'target': '..', 'kind': 'folder'})[0], 400)
                intent = {'vault': str(self.root), 'action': 'create', 'target': '.', 'kind': 'folder', 'name': 'Created'}
                self.assertEqual(post('/api/edit-preview', intent, Origin='https://not-local.test')[0], 403)
                _, preview = post('/api/edit-preview', intent)
                self.assertFalse((self.root / 'Created').exists())
                apply = {'vault': str(self.root), 'preview': preview['id']}
                self.assertEqual(post('/api/edit-apply', dict(apply, name='Different'))[0], 400)
                self.assertEqual(post('/api/edit-apply', apply, **{'X-Dashboard-Token': 'wrong'})[0], 403)
                self.assertEqual(post('/api/edit-apply', apply)[1]['status'], 'Completed')
                self.assertTrue((self.root / 'Created').is_dir())
                self.assertEqual(post('/api/edit-apply', apply)[0], 400)
            finally:
                server.shutdown()
                thread.join()
