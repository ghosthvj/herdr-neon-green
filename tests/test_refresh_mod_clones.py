import contextlib
import importlib.util
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

loader = importlib.util.spec_from_file_location('refresh', Path(__file__).resolve().parents[1] / 'refresh-mod-clones.py')
refresh = importlib.util.module_from_spec(loader)
sys.modules[loader.name] = refresh
loader.loader.exec_module(refresh)


class RefreshSafety(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.mods = self.home / 'mods'
        self.mods.mkdir()
        self.rules = {'tabs': [('const old = 1;', 'const updated = 1;', 1)],
                      'other': [('const old = 1;', 'const updated = 1;', 1)]}
        for name in self.rules:
            self.put(f'mods/{name}/main.js', b'const old = 1;\r\n')
        self.put('layouts/my-green.json', b'{"id":"local"}\n')
        self.put('installed.json', b'{"preserve":true}\n')

    def put(self, relative, data):
        file = self.home / relative
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        return file

    def snapshot(self):
        return {str(p.relative_to(self.home)): p.read_bytes() if p.is_file() else None
                for p in self.home.rglob('*')}

    def call(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(refresh, 'RULES', self.rules), patch.object(refresh, 'SIZE_MODS', set()), \
             patch.object(refresh, 'EXTRA_FILES', {}), patch.object(sys, 'argv', ['refresh', '--home', str(self.home), '--no-color', *args]), \
             contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = refresh.main()
        return code, out.getvalue(), err.getvalue()

    def test_dry_run_refuses_extra_files_without_touching_staging(self):
        self.put('mods/.tabs-green.staging/sentinel', b'keep')
        self.put('mods/tabs-green/main.js', b'const updated = 1;\r\n')
        self.put('mods/tabs-green/local.txt', b'keep')
        before = self.snapshot()
        code, out, err = self.call('--only', 'tabs', '--dry-run')
        self.assertEqual((code, err), (1, ''))
        self.assertIn('local.txt', out)
        self.assertEqual(self.snapshot(), before)

    def test_successful_dry_run_preserves_tree_and_directory_timestamps(self):
        self.put('mods/.tabs-green.staging/sentinel', b'keep')
        before = self.snapshot()
        timestamps = {p: p.stat().st_mtime_ns for p in (self.mods, self.mods / '.tabs-green.staging')}
        code, out, err = self.call('--only', 'tabs', '--dry-run', '--no-backup')
        self.assertEqual((code, err), (0, ''))
        self.assertIn('would create', out)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual({p: p.stat().st_mtime_ns for p in timestamps}, timestamps)

    def test_dry_run_and_apply_refuse_invalid_backup_root_without_writes(self):
        self.put('mods/tabs-green/main.js', b'const user = 1;\n')
        self.put('mod-backups', b'not a directory')
        before = self.snapshot()
        dry = self.call('--only', 'tabs', '--dry-run')
        apply = self.call('--only', 'tabs')
        for code, out, err in (dry, apply):
            self.assertEqual((code, err), (1, ''))
            self.assertIn('expected a real backup directory', out)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.call('--only', 'tabs', '--dry-run', '--no-backup')[::2], (0, ''))
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.call('--only', 'tabs', '--no-backup')[::2], (0, ''))
        self.assertEqual((self.home / 'mod-backups').read_bytes(), b'not a directory')

    def test_asset_only_drift_is_backed_up_and_repeat_is_a_noop(self):
        self.put('mods/tabs/asset.svg', b'new')
        self.put('mods/tabs-green/main.js', b'const updated = 1;\r\n')
        self.put('mods/tabs-green/asset.svg', b'old')
        code, out, err = self.call('--only', 'tabs')
        self.assertEqual((code, err), (0, ''))
        self.assertIn('refreshed', out)
        backups = list((self.home / 'mod-backups').glob('tabs-green.bak-*'))
        self.assertEqual([(p / 'asset.svg').read_bytes() for p in backups], [b'old'])
        self.assertEqual((self.mods / 'tabs-green/asset.svg').read_bytes(), b'new')
        self.assertEqual((self.mods / 'tabs-green/main.js').read_bytes(), b'const updated = 1;\r\n')
        self.assertFalse((self.mods / 'other-green').exists())
        self.assertEqual((self.home / 'installed.json').read_bytes(), b'{"preserve":true}\n')
        self.assertEqual((self.home / 'layouts/my-green.json').read_bytes(), b'{"id":"local"}\n')
        before = self.snapshot()
        inode = (self.mods / 'tabs-green').stat().st_ino
        code, out, err = self.call('--only', 'tabs', '--only', 'tabs')
        self.assertEqual((code, err), (0, ''))
        self.assertIn('already matches', out)
        self.assertEqual((self.mods / 'tabs-green').stat().st_ino, inode)
        self.assertEqual(self.snapshot(), before)

    def test_same_second_backups_are_distinct_and_keep_last_three(self):
        self.put('mods/tabs-green/main.js', b'const user = 0;\n')
        with patch.object(refresh.time, 'strftime', return_value='20260101-000000'):
            for version in range(1, 5):
                self.put('mods/tabs/asset.svg', str(version).encode())
                code, out, err = self.call('--only', 'tabs')
                self.assertEqual((code, err), (0, ''))
                self.assertIn('previous kept as mod-backups/', out.replace('\\', '/'))
        backups = (self.home / 'mod-backups').glob('tabs-green.bak-*')
        self.assertEqual(sorted((p / 'asset.svg').read_bytes() for p in backups), [b'1', b'2', b'3'])

    def test_backup_retention_orders_by_backup_time_not_original_clone_mtime(self):
        clone = self.put('mods/tabs-green/main.js', b'const user = 0;\n').parent
        with patch.object(refresh.time, 'strftime', side_effect=[f'20260101-00000{i}' for i in range(4)]):
            for version, mtime in enumerate([300, 100, 200, 400], start=1):
                os.utime(clone, (mtime, mtime))
                self.put('mods/tabs/asset.svg', str(version).encode())
                self.assertEqual(self.call('--only', 'tabs')[::2], (0, ''))
        backups = (self.home / 'mod-backups').glob('tabs-green.bak-*')
        self.assertEqual(sorted((p / 'asset.svg').read_bytes() for p in backups), [b'1', b'2', b'3'])

    def test_later_bad_anchor_prevents_any_selected_clone_from_changing(self):
        self.put('mods/other/main.js', b'const wrong = 1;\n')
        before = self.snapshot()
        code, out, err = self.call('--only', 'tabs', '--only', 'other')
        self.assertEqual((code, err), (1, ''))
        self.assertIn('refused', out)
        self.assertEqual(self.snapshot(), before)

    def test_failed_install_restores_selected_clones_even_without_backups(self):
        self.put('mods/tabs-green/main.js', b'const user = 1;\n')
        self.put('mods/other-green/main.js', b'const user = 2;\n')
        before = self.snapshot()
        rename, move = Path.rename, refresh.shutil.move
        tripped = False

        def fail_once(source, destination, action):
            nonlocal tripped
            if Path(destination) == self.mods / 'other-green' and not tripped:
                tripped = True
                raise OSError('injected replacement failure')
            return action(source, destination)

        with patch.object(Path, 'rename', lambda source, dest: fail_once(source, dest, rename)), \
             patch.object(refresh.shutil, 'move', lambda source, dest: fail_once(source, dest, move)):
            code, out, err = self.call('--only', 'tabs', '--only', 'other', '--no-backup')
        self.assertTrue(tripped)
        self.assertEqual((code, err), (1, ''))
        self.assertIn('injected replacement failure', out)
        self.assertEqual(self.snapshot(), before)
