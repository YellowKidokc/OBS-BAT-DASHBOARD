import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from dashboard.folder_edits import no_replace, parent_directory, plan_edit
from dashboard.server import Dashboard


class FolderEditTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base / 'Café Vault'
        self.root.mkdir()
        self.notes = self.root / 'Notes'
        self.notes.mkdir()
        self.note = self.notes / 'Original.md'
        self.note.write_bytes(b'preserve these bytes')
        self.app = Dashboard(self.base / 'jobs')
        self.app.approve(str(self.root))
        self.edits = self.app.edits

    def preview(self, action, target, kind, name):
        return self.edits.preview(self.app.confirmed_root(), action, target, kind, name)

    def apply(self, preview):
        return self.edits.apply(self.app.confirmed_root(), preview['id'], self.app.data)

    def test_preview_create_then_apply_once_with_recorded_result(self):
        preview = self.preview('create', 'Notes', 'folder', 'Résumé drafts')
        new = self.notes / 'Résumé drafts'
        self.assertEqual(preview['destination'], str(new))
        self.assertFalse(new.exists())
        self.assertFalse(self.app.data.exists())
        result = self.apply(preview)
        self.assertEqual(result['status'], 'Completed')
        self.assertTrue(new.is_dir())
        receipt = Path(result['receipt'])
        self.assertTrue(receipt.is_relative_to(self.app.data))
        self.assertEqual(json.loads(receipt.read_text())['destination'], str(new))
        self.assertTrue((receipt.parent / 'intent.json').is_file())
        with self.assertRaisesRegex(ValueError, 'no longer'):
            self.apply(preview)

    @unittest.skipUnless(sys.platform.startswith('linux') or sys.platform == 'win32', 'No no-replace rename backend')
    def test_rename_file_and_folder_without_changing_contents(self):
        preview = self.preview('rename', 'Notes/Original.md', 'file', 'New.md')
        self.assertEqual(preview['source'], str(self.note))
        self.assertIn('does not rewrite links', preview['warning'])
        self.assertTrue(self.note.exists())
        result = self.apply(preview)
        self.assertEqual(result['status'], 'Completed', result['summary'])
        self.assertFalse(self.note.exists())
        self.assertEqual((self.notes / 'New.md').read_bytes(), b'preserve these bytes')
        folder = self.preview('rename', 'Notes', 'folder', 'Research Notes')
        result = self.apply(folder)
        self.assertEqual(result['status'], 'Completed', result['summary'])
        self.assertEqual((self.root / 'Research Notes' / 'New.md').read_bytes(), b'preserve these bytes')

    def test_rejects_bad_names_scope_collisions_and_root_rename(self):
        (self.root / '.obsidian').mkdir()
        for invalid in ('../outside', 'folder/name', 'folder\\name', 'CON.txt', 'trailing.', ' ', '.git'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.preview('create', '.', 'folder', invalid)
        with self.assertRaisesRegex(ValueError, 'already exists'):
            self.preview('create', 'Notes', 'folder', 'Original.md')
        with self.assertRaisesRegex(ValueError, 'relative'):
            self.preview('create', '../outside', 'folder', 'New')
        with self.assertRaisesRegex(ValueError, 'does not edit'):
            self.preview('create', '.obsidian', 'folder', 'New')
        if sys.platform.startswith('linux') or sys.platform == 'win32':
            with self.assertRaisesRegex(ValueError, 'top folder'):
                self.preview('rename', '.', 'folder', 'Renamed')
        self.assertFalse(self.app.data.exists())

    def test_stale_parent_collision_reapproval_and_expiry(self):
        preview = self.preview('create', 'Notes', 'folder', 'New')
        (self.notes / 'New').write_bytes(b'keep me')
        with self.assertRaisesRegex(ValueError, 'stale'):
            self.apply(preview)
        self.assertEqual((self.notes / 'New').read_bytes(), b'keep me')

        preview = self.preview('create', 'Notes', 'folder', 'Other')
        (self.notes / 'another edit').touch()
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.apply(preview)
        self.assertFalse((self.notes / 'Other').exists())
        preview = self.preview('create', '.', 'folder', 'Not Created')
        self.app.approve(str(self.root))
        with self.assertRaisesRegex(ValueError, 'no longer'):
            self.apply(preview)
        with patch('dashboard.folder_edits.time.monotonic', return_value=100):
            preview = self.preview('create', '.', 'folder', 'Expired')
        with patch('dashboard.folder_edits.time.monotonic', return_value=500):
            with self.assertRaisesRegex(ValueError, 'expired'):
                self.apply(preview)
        self.assertFalse((self.root / 'Expired').exists())

    @unittest.skipUnless(sys.platform.startswith('linux') or sys.platform == 'win32', 'No no-replace rename backend')
    def test_native_rename_refuses_late_collision_and_changed_source(self):
        plan = plan_edit(self.root, 'rename', 'Notes/Original.md', 'file', 'New.md')
        with parent_directory(plan) as fd:
            # Simulate another process claiming the name after the last check.
            plan.destination.write_bytes(b'never replace')
            with self.assertRaises(FileExistsError):
                no_replace(plan.source, plan.destination, fd)
        self.assertEqual(plan.destination.read_bytes(), b'never replace')
        self.assertEqual(plan.source.read_bytes(), b'preserve these bytes')
        preview = self.preview('rename', 'Notes/Original.md', 'file', 'Other.md')
        self.note.write_bytes(b'changed after preview')
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.apply(preview)
        self.assertFalse((self.notes / 'Other.md').exists())
