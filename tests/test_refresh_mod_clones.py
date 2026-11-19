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
             patch.object(refresh, 'EXTRA_FILES', {}), patch.object(refresh, 'CANONICAL_MODS', set()), \
             patch.object(sys, 'argv', ['refresh', '--home', str(self.home), '--no-color', *args]), \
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


    def test_install_tolerates_a_filesystem_that_refuses_chmod(self):
        refused = OSError(22, 'Invalid argument')
        with patch.object(Path, 'chmod', side_effect=refused):
            code, out, err = self.call('--only', 'tabs')
        self.assertEqual((code, err), (0, ''), out)
        self.assertEqual((self.mods / 'tabs-green/main.js').read_bytes(), b'const updated = 1;\r\n')
        before = self.snapshot()
        with patch.object(Path, 'chmod', side_effect=refused):
            code, out, err = self.call('--only', 'tabs')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('already matches', out)
        self.assertEqual(self.snapshot(), before)

class RefreshInstallRecheck(unittest.TestCase):
    """Herdr writes into its mods while this runs; the pre-install re-check compares bytes only."""

    root = Path(__file__).resolve().parents[1]
    fixture = root / 'tests/fixtures/herdr-v0.1.16'
    flags = ('--only', 'agents', '--only', 'tabs', '--only', 'activity')

    def build_home(self, directory):
        home = Path(directory) / 'home'
        (home / 'layouts').mkdir(parents=True)
        (home / 'layouts/my-green.json').write_bytes(b'{"content":{"mod":"activity-green"}}\n')
        for name in ('agents', 'tabs'):
            target = home / 'mods' / name / 'main.js'
            target.parent.mkdir(parents=True)
            target.write_bytes((self.fixture / f'{name}.js').read_bytes())
        return home

    def run_refresh(self, home, drift=None):
        write_tree, fired = refresh.write_tree, []

        def hooked(target_root, output):
            write_tree(target_root, output)
            if drift is not None and not fired:
                fired.append(True)
                drift(home)

        refresh.write_tree = hooked
        argv, out, err = sys.argv, io.StringIO(), io.StringIO()
        sys.argv = ['refresh-mod-clones.py', '--home', str(home), '--no-color', *self.flags]
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = refresh.main()
        finally:
            sys.argv = argv
            refresh.write_tree = write_tree
        return code, out.getvalue(), err.getvalue(), bool(fired)

    def arm(self, home):
        for name in ('agents', 'tabs', 'activity'):
            main = home / 'mods' / f'{name}-green' / 'main.js'
            main.write_bytes(main.read_bytes() + b'\n// local tweak\n')

    def test_mode_change_between_planning_and_install_is_not_a_change(self):
        with tempfile.TemporaryDirectory() as directory:
            home = self.build_home(directory)
            self.assertEqual(self.run_refresh(home)[0], 0)
            self.arm(home)

            def herdr_chmods(target):
                os.chmod(target, 0o700)
                for path in sorted(target.rglob('*')):
                    os.chmod(path, 0o700 if path.is_dir() else 0o600)

            code, out, err, fired = self.run_refresh(
                home, lambda _home: [herdr_chmods(home / 'mods' / f'{name}-green') for name in ('agents', 'tabs', 'activity')])
            self.assertTrue(fired)
            self.assertEqual((code, err), (0, ''), out)
            self.assertNotIn('clone changed since planning', out)
            self.assertRegex(out, r'refreshed\s+3')

    def test_content_change_between_planning_and_install_still_refuses(self):
        with tempfile.TemporaryDirectory() as directory:
            home = self.build_home(directory)
            self.assertEqual(self.run_refresh(home)[0], 0)
            self.arm(home)

            code, out, err, fired = self.run_refresh(
                home, lambda h: (h / 'mods/tabs-green/main.js').write_bytes(b'// herdr rewrote this\n'))
            self.assertTrue(fired)
            self.assertEqual((code, err), (1, ''), out)
            self.assertIn('clone changed since planning', out)
            self.assertIn('no selected clone was replaced', out)
            self.assertEqual((home / 'mods/tabs-green/main.js').read_bytes(), b'// herdr rewrote this\n')
            for name in ('agents', 'activity'):
                self.assertTrue((home / 'mods' / f'{name}-green/main.js').read_bytes().endswith(b'// local tweak\n'))
            self.assertFalse((home / 'mod-backups').exists())


    def test_mixed_mode_and_content_drift_refuses_and_leaves_no_staging(self):
        with tempfile.TemporaryDirectory() as directory:
            home = self.build_home(directory)
            self.assertEqual(self.run_refresh(home)[0], 0)
            self.arm(home)

            def drift(h):
                os.chmod(h / 'mods/agents-green', 0o700)
                (h / 'mods/tabs-green/main.js').write_bytes(b'// herdr rewrote this\n')

            code, out, err, fired = self.run_refresh(home, drift)
            self.assertTrue(fired)
            self.assertEqual((code, err), (1, ''), out)
            self.assertIn('clone changed since planning', out)
            self.assertIn('no selected clone was replaced', out)
            self.assertEqual(sorted(p.name for p in (home / 'mods').glob('.refresh-*')), [])
            self.assertFalse((home / 'mod-backups').exists())
            self.assertTrue((home / 'mods/agents-green/main.js').read_bytes().endswith(b'// local tweak\n'))
            self.assertTrue((home / 'mods/activity-green/main.js').read_bytes().endswith(b'// local tweak\n'))


class RefreshModeDrift(unittest.TestCase):
    """Permission bits are not portable (a Windows drive under WSL reports none); only bytes decide."""

    root = Path(__file__).resolve().parents[1]
    fixture = root / 'tests/fixtures/herdr-v0.1.16'

    def run_refresh(self, home, *args):
        import subprocess
        return subprocess.run([sys.executable, '-B', str(self.root / 'refresh-mod-clones.py'),
                               '--home', str(home), '--no-color', *args], capture_output=True, text=True)

    def build_home(self, root):
        home = Path(root) / 'home'
        (home / 'layouts').mkdir(parents=True)
        (home / 'layouts/my-green.json').write_bytes(b'{"content":{"mod":"activity-green"}}\n')
        for name in ('agents', 'tabs'):
            target = home / 'mods' / name / 'main.js'
            target.parent.mkdir(parents=True)
            target.write_bytes((self.fixture / f'{name}.js').read_bytes())
        (home / 'mods/tabs/empty.txt').write_bytes(b'')
        (home / 'mods/tabs/nested').mkdir()
        (home / 'mods/tabs/nested/a.txt').write_bytes(b'a\n')
        return home

    def chmod_tree(self, root, files, directories):
        for path in sorted(root.rglob('*'), key=lambda p: (p.is_dir(), -len(p.parts))):
            os.chmod(path, directories if path.is_dir() else files)

    def snapshot(self, home):
        return {path.relative_to(home): (path.lstat().st_ino, path.read_bytes() if path.is_file() else None)
                for path in Path(home).rglob('*')}

    def test_directory_and_source_mode_drift_does_not_refresh(self):
        flags = ('--only', 'agents', '--only', 'tabs', '--only', 'activity')
        with tempfile.TemporaryDirectory() as directory:
            home = self.build_home(directory)
            self.assertEqual(self.run_refresh(home, *flags).returncode, 0)
            self.chmod_tree(home / 'mods/tabs-green', 0o644, 0o755)
            self.chmod_tree(home / 'mods/tabs', 0o600, 0o700)
            before = self.snapshot(home)
            for options in (('--dry-run',), ()):
                result = self.run_refresh(home, *flags, *options)
                self.assertEqual((result.returncode, result.stderr), (0, ''), result.stdout)
                self.assertIn('already matches 3', result.stdout)
                self.assertEqual(self.snapshot(home), before)
            self.assertEqual((home / 'mods/tabs-green/empty.txt').read_bytes(), b'')
            self.assertEqual((home / 'mods/tabs-green/nested/a.txt').read_bytes(), b'a\n')
            self.assertFalse((home / 'mod-backups').exists())

    def test_mode_drift_does_not_hide_real_content_drift(self):
        flags = ('--only', 'agents', '--only', 'tabs', '--only', 'activity')
        with tempfile.TemporaryDirectory() as directory:
            home = self.build_home(directory)
            self.assertEqual(self.run_refresh(home, *flags).returncode, 0)
            self.chmod_tree(home / 'mods/tabs-green', 0o700, 0o700)
            inode = (home / 'mods/tabs-green').stat().st_ino
            edited = home / 'mods/activity-green/model.js'
            edited.write_bytes(b'// locally edited\n')
            result = self.run_refresh(home, *flags)
            self.assertEqual((result.returncode, result.stderr), (0, ''), result.stdout)
            self.assertIn('refreshed       1', result.stdout)
            self.assertIn('already matches 2', result.stdout)
            self.assertEqual((home / 'mods/tabs-green').stat().st_ino, inode)
            self.assertEqual(edited.read_bytes(), (self.root / 'mods/activity-green/model.js').read_bytes())


class RefreshCanonical(unittest.TestCase):
    root = Path(__file__).resolve().parents[1]
    fixture = root / 'tests/fixtures/herdr-v0.1.16'

    def run_refresh(self, home, *args):
        import subprocess
        return subprocess.run([sys.executable, '-B', str(self.root / 'refresh-mod-clones.py'),
                               '--home', str(home), '--no-color', *args], capture_output=True, text=True)

    def test_v0116_bases_regenerate_canonical_agents_and_tabs(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            for name, eol in (('agents', b'\r\n'), ('tabs', b'\n')):
                source = home / 'mods' / name / 'main.js'
                source.parent.mkdir(parents=True)
                base = (self.fixture / f'{name}.js').read_bytes().replace(b'\r\n', b'\n')
                source.write_bytes(base.replace(b'\n', eol))
            result = self.run_refresh(home, '--only', 'agents', '--only', 'tabs')
            self.assertEqual((result.returncode, result.stderr), (0, ''), result.stdout)
            for name, eol in (('agents', b'\r\n'), ('tabs', b'\n')):
                clone = home / 'mods' / f'{name}-green'
                target = (self.root / 'mods' / f'{name}-green' / 'main.js').read_bytes().replace(b'\r\n', b'\n')
                self.assertEqual((clone / 'main.js').read_bytes(), target.replace(b'\n', eol))
                self.assertFalse(list(clone.glob('*.test.mjs')))
            self.assertEqual((home / 'mods/agents-green/activity-probe.js').read_bytes(),
                             (self.root / 'mods/agents-green/activity-probe.js').read_bytes())

    def test_overlay_preserves_unowned_mixed_line_endings(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            source = home / 'mods/tabs/main.js'
            source.parent.mkdir(parents=True)
            base = (self.fixture / 'tabs.js').read_bytes().replace(b'\r\n', b'\n')
            tail = b'\n// upstream LF marker\n// upstream CRLF marker\r\n'
            source.write_bytes(base + tail)
            result = self.run_refresh(home, '--only', 'tabs')
            self.assertEqual((result.returncode, result.stderr), (0, ''), result.stdout)
            clone = home / 'mods/tabs-green/main.js'
            canonical = (self.root / 'mods/tabs-green/main.js').read_bytes().replace(b'\r\n', b'\n')
            self.assertEqual(clone.read_bytes(), canonical + tail)

    def test_overlay_preserves_unowned_changes_and_refuses_drift_at_anchor(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            source = home / 'mods/tabs/main.js'
            source.parent.mkdir(parents=True)
            base = (self.fixture / 'tabs.js').read_bytes().replace(b'\r\n', b'\n')
            marker = b'\n// Unrelated upstream addition.\n'
            source.write_bytes(base + marker)
            result = self.run_refresh(home, '--only', 'tabs')
            self.assertEqual((result.returncode, result.stderr), (0, ''), result.stdout)
            clone = home / 'mods/tabs-green/main.js'
            before = clone.read_bytes()
            self.assertTrue(before.endswith(marker))
            anchor = b'const name = label(c, lead);'
            self.assertIn(anchor, base)
            source.write_bytes(base.replace(anchor, b'const name = c.name;', 1))
            result = self.run_refresh(home, '--only', 'tabs')
            self.assertEqual((result.returncode, result.stderr), (1, ''), result.stdout)
            self.assertIn('canonical overlay', result.stdout)
            self.assertEqual(clone.read_bytes(), before)


    def prepare_activity_layout(self, home):
        paths = {'layouts/my-green.json': b'{"children":[{"id":"files","content":{"mod":"better-files"}},{"content":{"mod":"activity-green"}}]}\n',
                 'installed.json': b'{"keep":true}\n', 'shared.json': b'{"keep":true}\n'}
        for name, data in paths.items():
            path = home / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        for name in ('agents', 'tabs'):
            target = home / 'mods' / name / 'main.js'
            target.parent.mkdir(parents=True)
            target.write_bytes((self.fixture / f'{name}.js').read_bytes())
        return paths

    def test_activity_dependencies_require_explicit_selection_without_touching_layout(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            preserved = self.prepare_activity_layout(home)
            invalid = [(['--only', 'tabs'], 'requires Activity'), (['--only', 'activity'], 'requires Agents')]
            for args, diagnostic in invalid:
                before = set(home.rglob('*'))
                for flags in ([], ['--dry-run']):
                    result = self.run_refresh(home, *args, *flags)
                    self.assertEqual((result.returncode, result.stderr), (1, ''), result.stdout)
                    self.assertIn(diagnostic, result.stdout)
                    self.assertEqual(set(home.rglob('*')), before)
            args = ['--only', 'agents', '--only', 'tabs', '--only', 'activity']
            before = set(home.rglob('*'))
            dry = self.run_refresh(home, *args, '--dry-run')
            self.assertEqual((dry.returncode, dry.stderr), (0, ''), dry.stdout)
            self.assertIn('activity -> activity-green', dry.stdout)
            self.assertEqual(set(home.rglob('*')), before)
            apply = self.run_refresh(home, *args)
            self.assertEqual((apply.returncode, apply.stderr), (0, ''), apply.stdout)
            activity = home / 'mods/activity-green'
            self.assertEqual({p.name for p in activity.iterdir()}, {'activity.svg', 'main.js', 'mod.json', 'model.js'})
            for path in activity.iterdir():
                self.assertEqual(path.read_bytes(), (self.root / 'mods/activity-green' / path.name).read_bytes())
            for path, data in preserved.items():
                self.assertEqual((home / path).read_bytes(), data)
            self.assertEqual(self.run_refresh(home, '--only', 'tabs').returncode, 0)
            self.assertEqual(self.run_refresh(home, '--only', 'activity').returncode, 0)
            self.assertFalse((home / 'mod-backups').exists())

    def test_only_tabs_does_not_require_or_install_activity_without_a_layout_binding(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            self.prepare_activity_layout(home)
            (home / 'layouts/my-green.json').write_bytes(b'{"content":{"mod":"better-files"}}')
            result = self.run_refresh(home, '--only', 'tabs')
            self.assertEqual((result.returncode, result.stderr), (0, ''), result.stdout)
            self.assertTrue((home / 'mods/tabs-green/main.js').is_file())
            self.assertFalse((home / 'mods/activity-green').exists())
            self.assertFalse((home / 'mods/agents-green').exists())


    def test_broken_installed_dependencies_are_refused_without_writes(self):
        cases = (
            ('agents-green/activity-probe.js', b'export {};\n', 'activity', 'requires Agents'),
            ('activity-green/mod.json', b'{\n', 'tabs', 'requires Activity'),
        )
        for relative, payload, selection, diagnostic in cases:
            with self.subTest(dependency=relative), tempfile.TemporaryDirectory() as directory:
                home = Path(directory)
                self.prepare_activity_layout(home)
                setup = self.run_refresh(home, '--only', 'agents', '--only', 'activity')
                self.assertEqual((setup.returncode, setup.stderr), (0, ''), setup.stdout)
                if selection == 'activity':
                    dest = home / 'mods/activity-green'
                    for path in dest.iterdir():
                        path.unlink()
                    dest.rmdir()
                (home / 'mods' / relative).write_bytes(payload)
                def snapshot():
                    return {p.relative_to(home): (p.stat().st_ino, p.stat().st_mtime_ns,
                            p.read_bytes() if p.is_file() else None) for p in home.rglob('*')}
                before = snapshot()
                for flags in (('--dry-run',), ()):
                    with self.subTest(flags=flags):
                        result = self.run_refresh(home, '--only', selection, *flags)
                        self.assertEqual((result.returncode, result.stderr), (1, ''), result.stdout)
                        self.assertIn(diagnostic, result.stdout)
                        self.assertEqual(snapshot(), before)


    def test_herdr_generated_files_in_a_clone_do_not_block_a_refresh(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            self.prepare_activity_layout(home)
            flags = ('--only', 'agents', '--only', 'tabs', '--only', 'activity')
            self.assertEqual(self.run_refresh(home, *flags).returncode, 0)
            generated = [home / 'mods/tabs-green/gpui-kit.d.ts', home / 'mods/tabs-green/jsconfig.json',
                         home / 'mods/activity-green/gpui-kit.d.ts', home / 'mods/activity-green/jsconfig.json']
            for path in generated:
                path.write_bytes(b'// Herdr regenerates this per installed mod\n')
            before = {p: p.read_bytes() for p in generated}
            def snapshot():
                return {p.relative_to(home): (p.stat().st_ino, p.read_bytes() if p.is_file() else None)
                        for p in home.rglob('*') if p.name not in ('gpui-kit.d.ts', 'jsconfig.json')}
            baseline = snapshot()
            for options in (('--dry-run',), ()):
                result = self.run_refresh(home, *flags, *options)
                self.assertEqual((result.returncode, result.stderr), (0, ''), result.stdout)
                self.assertNotIn('files this run would drop', result.stdout)
                self.assertEqual(snapshot(), baseline)
            self.assertEqual({p: p.read_bytes() for p in generated}, before)

    def test_other_unexpected_files_still_refuse(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            self.prepare_activity_layout(home)
            flags = ('--only', 'agents', '--only', 'tabs', '--only', 'activity')
            self.assertEqual(self.run_refresh(home, *flags).returncode, 0)
            (home / 'mods/tabs-green/notes.txt').write_bytes(b'mine\n')
            result = self.run_refresh(home, *flags)
            self.assertEqual((result.returncode, result.stderr), (1, ''), result.stdout)
            self.assertIn('files this run would drop', result.stdout)

    def test_embedded_resources_keep_installed_crlf_when_content_matches(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            self.prepare_activity_layout(home)
            flags = ('--only', 'agents', '--only', 'tabs', '--only', 'activity')
            result = self.run_refresh(home, *flags)
            self.assertEqual((result.returncode, result.stderr), (0, ''), result.stdout)
            files = [home / 'mods/agents-green/activity-probe.js', *sorted((home / 'mods/activity-green').iterdir())]
            for file in files:
                file.write_bytes(file.read_bytes().replace(b'\n', b'\r\n'))
            def snapshot():
                return {p.relative_to(home): (p.stat().st_ino, p.stat().st_mtime_ns,
                        p.read_bytes() if p.is_file() else None) for p in home.rglob('*')}
            before = snapshot()
            for options in (('--dry-run',), ()):
                result = self.run_refresh(home, *flags, *options)
                self.assertEqual((result.returncode, result.stderr), (0, ''), result.stdout)
                self.assertEqual(result.stdout.count('already matches (nothing written)'), 3, result.stdout)
                self.assertEqual(snapshot(), before)

    def test_embedded_bundle_matches_its_source_files(self):
        import subprocess

        helper = self.root / 'tools/sync-refresh-bundle.py'
        script = self.root / 'refresh-mod-clones.py'
        before = script.read_bytes(), script.stat().st_mtime_ns
        result = subprocess.run([sys.executable, '-B', str(helper), '--check'], capture_output=True)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b'', b''))
        self.assertEqual((script.read_bytes(), script.stat().st_mtime_ns), before)

    def test_standalone_script_refreshes_without_checkout_or_companions(self):
        import shutil
        import subprocess

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            isolated = root / 'standalone'
            isolated.mkdir()
            standalone = isolated / 'refresh-mod-clones.py'
            shutil.copyfile(self.root / standalone.name, standalone)
            home = root / 'home'
            protected = self.prepare_activity_layout(home)
            flags = ['--only', 'agents', '--only', 'tabs', '--only', 'activity']
            def run(*options):
                return subprocess.run([sys.executable, '-B', str(standalone), '--home', str(home),
                                       '--no-color', *options], cwd=isolated, capture_output=True, text=True)
            def snapshot():
                return {p.relative_to(root): (p.stat().st_ino, p.stat().st_mtime_ns,
                                             p.read_bytes() if p.is_file() else None)
                        for p in root.rglob('*')}
            before = snapshot()
            preview = run(*flags, '--dry-run')
            self.assertEqual((preview.returncode, preview.stderr), (0, ''), preview.stdout)
            self.assertIn('would create', preview.stdout)
            self.assertEqual(snapshot(), before)
            applied = run(*flags)
            self.assertEqual((applied.returncode, applied.stderr), (0, ''), applied.stdout)
            for name, files in {'agents-green': ['main.js', 'activity-probe.js'], 'tabs-green': ['main.js'],
                                'activity-green': ['main.js', 'mod.json', 'model.js', 'activity.svg']}.items():
                for file in files:
                    source = (self.root / 'mods' / name / file).read_bytes().replace(b'\r\n', b'\n')
                    result = (home / 'mods' / name / file).read_bytes().replace(b'\r\n', b'\n')
                    self.assertEqual(result, source)
            for relative, contents in protected.items():
                self.assertEqual((home / relative).read_bytes(), contents)
            self.assertEqual(list(isolated.iterdir()), [standalone])
            after = snapshot()
            repeat = run('--only', 'tabs', '--only', 'activity')
            self.assertEqual((repeat.returncode, repeat.stderr), (0, ''), repeat.stdout)
            self.assertIn('already matches', repeat.stdout)
            self.assertEqual(snapshot(), after)


    def test_refresh_keeps_generated_files_when_a_clone_is_rewritten(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            self.prepare_activity_layout(home)
            flags = ('--only', 'agents', '--only', 'tabs', '--only', 'activity')
            self.assertEqual(self.run_refresh(home, *flags).returncode, 0)
            generated = [home / 'mods/tabs-green/gpui-kit.d.ts', home / 'mods/tabs-green/herdr.d.ts',
                         home / 'mods/tabs-green/jsconfig.json']
            for path in generated:
                path.write_bytes(b'// Herdr generates this per installed mod\n')
            expected = {p: p.read_bytes() for p in generated}
            source = home / 'mods/tabs/main.js'
            source.write_bytes(source.read_bytes() + b'\n// upstream addition\n')
            preview = self.run_refresh(home, *flags, '--dry-run')
            self.assertEqual((preview.returncode, preview.stderr), (0, ''), preview.stdout)
            self.assertIn('would refresh', preview.stdout)
            applied = self.run_refresh(home, *flags)
            self.assertEqual((applied.returncode, applied.stderr), (0, ''), applied.stdout)
            self.assertIn('refreshed', applied.stdout)
            self.assertEqual({p: p.read_bytes() for p in generated}, expected)

    def test_generated_files_in_a_base_mod_are_not_cloned_and_repeat_settles(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            self.prepare_activity_layout(home)
            for name in ('agents', 'tabs'):
                for generated in ('gpui-kit.d.ts', 'herdr.d.ts', 'jsconfig.json'):
                    (home / 'mods' / name / generated).write_bytes(b'// Herdr generates this per installed mod\n')
            flags = ('--only', 'agents', '--only', 'tabs', '--only', 'activity')
            first = self.run_refresh(home, *flags)
            self.assertEqual((first.returncode, first.stderr), (0, ''), first.stdout)
            for name in ('agents-green', 'tabs-green'):
                for generated in ('gpui-kit.d.ts', 'herdr.d.ts', 'jsconfig.json'):
                    self.assertFalse((home / 'mods' / name / generated).exists(), (name, generated))
            repeat = self.run_refresh(home, *flags)
            self.assertEqual((repeat.returncode, repeat.stderr), (0, ''), repeat.stdout)
            self.assertIn('refreshed       0', repeat.stdout)
            self.assertFalse((home / 'mod-backups').exists())


    def test_generated_files_survive_a_rewrite_without_backups(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            self.prepare_activity_layout(home)
            flags = ('--only', 'agents', '--only', 'tabs', '--only', 'activity')
            self.assertEqual(self.run_refresh(home, *flags).returncode, 0)
            stubs = {home / 'mods/tabs-green/herdr.d.ts': b'// stub\r\n// no final newline',
                     home / 'mods/agents-green/gpui-kit.d.ts': b'{"agents":true}',
                     home / 'mods/activity-green/jsconfig.json': b''}
            for path, data in stubs.items():
                path.write_bytes(data)
            expected = {path: path.read_bytes() for path in stubs}
            for mod in ('tabs', 'agents'):
                source = home / 'mods' / mod / 'main.js'
                source.write_bytes(source.read_bytes() + b'\n// upstream addition\n')
            (home / 'mods/activity-green/main.js').write_bytes(b'// locally edited\n')
            applied = self.run_refresh(home, *flags, '--no-backup')
            self.assertEqual((applied.returncode, applied.stderr), (0, ''), applied.stdout)
            self.assertIn('refreshed       3', applied.stdout)
            self.assertNotIn('previous kept', applied.stdout)
            self.assertEqual({path: path.read_bytes() for path in stubs}, expected)
            self.assertFalse((home / 'mod-backups').exists())

    def test_refusal_ignores_generated_but_names_other_extra_files(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            self.prepare_activity_layout(home)
            flags = ('--only', 'agents', '--only', 'tabs', '--only', 'activity')
            self.assertEqual(self.run_refresh(home, *flags).returncode, 0)
            (home / 'mods/tabs-green/herdr.d.ts').write_bytes(b'// stub\r\n')
            (home / 'mods/tabs-green/notes.txt').write_bytes(b'mine\n')
            (home / 'mods/tabs-green/nested').mkdir()
            (home / 'mods/tabs-green/nested/extra.js').write_bytes(b'nested\n')
            source = home / 'mods/tabs/main.js'
            source.write_bytes(source.read_bytes() + b'\n// upstream addition\n')
            def snapshot():
                return {p.relative_to(home): (p.stat().st_ino, p.read_bytes() if p.is_file() else None)
                        for p in home.rglob('*')}
            before = snapshot()
            result = self.run_refresh(home, *flags)
            self.assertEqual((result.returncode, result.stderr), (1, ''), result.stdout)
            self.assertIn('notes.txt', result.stdout)
            self.assertIn('nested/extra.js', result.stdout)
            self.assertNotIn('herdr.d.ts', result.stdout)
            self.assertEqual(snapshot(), before)


    def test_permission_bits_alone_do_not_trigger_a_refresh(self):
        # Windows drives (WSL /mnt/c) do not keep POSIX modes; the same content must settle.
        import os
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            self.prepare_activity_layout(home)
            flags = ('--only', 'agents', '--only', 'tabs', '--only', 'activity')
            self.assertEqual(self.run_refresh(home, *flags).returncode, 0)
            for path in [home / 'mods/agents-green/activity-probe.js', *(home / 'mods/activity-green').iterdir()]:
                os.chmod(path, 0o777)
            def snapshot():
                return {p.relative_to(home): p.read_bytes() for p in home.rglob('*') if p.is_file()}
            before = snapshot()
            for options in (('--dry-run',), ()):
                result = self.run_refresh(home, *flags, *options)
                self.assertEqual((result.returncode, result.stderr), (0, ''), result.stdout)
                self.assertIn('already matches 3', result.stdout)
                self.assertEqual(snapshot(), before)
            self.assertFalse((home / 'mod-backups').exists())
