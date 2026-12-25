import contextlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import textwrap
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

    def test_a_colour_remap_applies_whatever_the_occurrence_count(self):
        # A pure colour remap is global by nature: pinning it to one occurrence is what
        # breaks on every Herdr update that adds another use of the same colour.
        self.rules['hue'] = [('const old = 1;', 'var fresh = 1;', refresh.ANY)]
        self.put('mods/hue/main.js', b'const old = 1;\nconst old = 1;\nconst old = 1;\n')
        code, out, err = self.call('--only', 'hue', '--dry-run')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('would create', out)

    def test_a_colour_remap_refuses_when_the_rule_matches_nothing(self):
        self.rules['gone'] = [('const absent = 1;', 'var fresh = 1;', refresh.ANY)]
        self.put('mods/gone/main.js', b'const old = 1;\n')
        code, out, err = self.call('--only', 'gone', '--dry-run')
        self.assertEqual((code, err), (1, ''), out)
        self.assertIn('no longer appears', out)

    def test_a_count_mismatch_points_at_the_installed_file_lines(self):
        # An earlier rule that inserts lines must not shift the line numbers reported for a
        # later rule: the reader greps the installed file, not the half-patched text.
        self.rules['shift'] = [('const anchor = 0;', 'const anchor = 0;{{eol}}const added = 1;', 1),
                               ('const old = 1;', 'const new = 1;', 3)]
        self.put('mods/shift/main.js', b'const anchor = 0;\nconst old = 1;\n')
        code, out, err = self.call('--only', 'shift', '--dry-run')
        self.assertEqual((code, err), (1, ''), out)
        self.assertIn('found 1', out)
        self.assertIn('line 2', out)

    def test_a_rule_count_mismatch_says_where_the_matches_are(self):
        # The refusal has to be actionable on its own: which lines of the installed mod
        # the rule collided with, so the rule can be updated without a second look.
        self.rules['many'] = [('const old = 1;', 'const new = 1;', 3)]
        self.put('mods/many/main.js', b'const old = 1;\nconst mid = 0;\nconst old = 1;\n')
        code, out, err = self.call('--only', 'many', '--dry-run')
        self.assertEqual((code, err), (1, ''), out)
        self.assertIn('found 2', out)
        self.assertIn('lines 1, 3', out)

    def test_a_refusal_does_not_hide_the_mods_that_would_refresh(self):
        # One failing mod aborts the transaction, but the report must still say what else
        # was pending: hiding it makes the summary claim nothing needs refreshing.
        self.rules['broken'] = [('const old = 1;', 'const other = 1;', 2)]
        self.put('mods/broken/main.js', b'const old = 1;\r\n')
        self.put('mods/tabs-green/main.js', b'const old = 1;\r\n')
        code, out, err = self.call('--only', 'broken', '--only', 'tabs', '--dry-run')
        self.assertEqual((code, err), (1, ''))
        self.assertIn('tabs-green', out)
        self.assertRegex(out, r'would refresh\s+1\s+tabs')
        self.assertRegex(out, r'refused\s+1\s+broken')

    def test_dry_run_refuses_extra_files_without_touching_staging(self):
        self.put('mods/.tabs-green.staging/sentinel', b'keep')
        self.put('mods/tabs-green/main.js', b'const updated = 1;\r\n')
        self.put('mods/tabs-green/local.txt', b'keep')
        before = self.snapshot()
        code, out, err = self.call('--only', 'tabs', '--dry-run')
        self.assertEqual((code, err), (1, ''))
        self.assertIn('local.txt', out)
        self.assertEqual(self.snapshot(), before)

    def test_repo_owned_tests_survive_a_refresh_instead_of_refusing(self):
        # The checkout ships *.test.mjs beside the clone; a rerun must carry them over,
        # not refuse and not drop them.
        self.put('mods/tabs-green/main.js', b'const updated = 1;\r\n')
        test = b'import "node:test";\r\n'
        self.put('mods/tabs-green/titles.test.mjs', test)
        code, out, err = self.call('--only', 'tabs')
        self.assertEqual((code, err), (0, ''), out)
        self.assertEqual((self.home / 'mods/tabs-green/titles.test.mjs').read_bytes(), test)
        self.assertNotIn('would drop', out)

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

class RefreshAssets(unittest.TestCase):
    """The bundled personalization files install next to the clones, without clobbering hand edits."""

    assets = ('layouts/my-green.json', 'themes/verde-neon-cyber.json',
              'themes/verde-neon-elegant.json', 'settings.json')

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.mods = self.home / 'mods'
        self.mods.mkdir()
        self.rules = {'tabs': [('const old = 1;', 'const updated = 1;', 1)]}
        for name in self.rules:
            self.put(f'mods/{name}/main.js', b'const old = 1;\r\n')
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

    def backup_names(self):
        return sorted(p.name for p in (self.home / 'mod-backups').iterdir()) if (self.home / 'mod-backups').exists() else []

    def test_plain_run_installs_all_four_assets_on_an_empty_home(self):
        code, out, err = self.call()
        self.assertEqual((code, err), (0, ''))
        for relative in self.assets:
            self.assertEqual((self.home / relative).read_bytes(), refresh.embedded_resource(relative))
        self.assertIn('created', out)
        self.assertIn('refreshed', out)
        before = self.snapshot()
        code, out, err = self.call()
        self.assertEqual((code, err), (0, ''))
        self.assertIn('already matches', out)
        self.assertEqual(self.snapshot(), before)

    def test_identical_assets_write_nothing(self):
        for relative in self.assets:
            self.put(relative, refresh.embedded_resource(relative))
        flags = ('--only', 'layout', '--only', 'themes', '--only', 'settings')
        before = self.snapshot()
        code, out, err = self.call(*flags)
        self.assertEqual((code, err), (0, ''))
        for relative in self.assets:
            self.assertIn(relative, out)
        self.assertNotIn('previous kept', out)
        self.assertEqual(self.backup_names(), [])
        self.assertEqual(self.snapshot(), before)

    def test_differing_settings_refuse_without_force(self):
        self.put('settings.json', b'{"theme":"other"}\n')
        before = self.snapshot()
        code, out, err = self.call()
        self.assertEqual((code, err), (1, ''))
        self.assertIn('settings.json', out)
        self.assertIn('--force', out)
        self.assertEqual((self.home / 'settings.json').read_bytes(), b'{"theme":"other"}\n')
        self.assertEqual(self.backup_names(), [])
        # The other three assets are independent: missing ones still install, clones still refresh.
        self.assertEqual((self.home / 'layouts/my-green.json').read_bytes(), refresh.embedded_resource('layouts/my-green.json'))
        self.assertEqual((self.home / 'installed.json').read_bytes(), b'{"preserve":true}\n')
        self.assertEqual((self.home / 'themes/verde-neon-cyber.json').read_bytes(),
                         refresh.embedded_resource('themes/verde-neon-cyber.json'))
        self.assertEqual((self.home / 'themes/verde-neon-elegant.json').read_bytes(),
                         refresh.embedded_resource('themes/verde-neon-elegant.json'))

    def test_dry_run_writes_nothing_when_assets_are_missing(self):
        before = self.snapshot()
        code, out, err = self.call('--dry-run')
        self.assertEqual((code, err), (0, ''))
        self.assertIn('would create', out)
        for relative in self.assets:
            self.assertIn(relative, out)
            self.assertFalse((self.home / relative).exists())
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.backup_names(), [])

    def test_dry_run_reports_differing_assets_and_writes_nothing(self):
        for relative in self.assets:
            self.put(relative, b'{"stale":true}\n')
        before = self.snapshot()
        code, out, err = self.call('--dry-run')
        self.assertEqual((code, err), (1, ''))
        self.assertIn('--force', out)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.backup_names(), [])
        code, out, err = self.call('--dry-run', '--force')
        self.assertEqual((code, err), (0, ''))
        self.assertIn('would replace', out)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.backup_names(), [])

    def test_force_replaces_differing_assets_and_backs_up_previous(self):
        for relative in self.assets:
            self.put(relative, b'{"hand edited":true}\n')
        code, out, err = self.call('--force')
        self.assertEqual((code, err), (0, ''))
        for relative in self.assets:
            self.assertEqual((self.home / relative).read_bytes(), refresh.embedded_resource(relative))
        backs = {relative: list((self.home / 'mod-backups').glob(Path(relative).name + '.bak-*'))
                 for relative in self.assets}
        self.assertTrue(all(len(paths) == 1 for paths in backs.values()), backs)
        for relative, paths in backs.items():
            self.assertEqual(paths[0].read_bytes(), b'{"hand edited":true}\n')
        self.assertIn('previous kept as mod-backups/', out.replace('\\', '/'))
        before = self.snapshot()
        code, out, err = self.call()
        self.assertEqual((code, err), (0, ''))
        self.assertIn('already matches', out)
        self.assertEqual(self.snapshot(), before)

    def test_force_only_touches_differing_assets(self):
        differing = 'settings.json'
        self.put(differing, b'{"hand edited":true}\n')
        for relative in set(self.assets) - {differing}:
            self.put(relative, refresh.embedded_resource(relative))
        flags = ('--only', 'layout', '--only', 'themes', '--only', 'settings')
        before = self.snapshot()
        code, out, err = self.call(*flags, '--force')
        self.assertEqual((code, err), (0, ''))
        self.assertEqual((self.home / 'settings.json').read_bytes(), refresh.embedded_resource('settings.json'))
        self.assertEqual(self.backup_names(),
                         [p.name for p in (self.home / 'mod-backups').glob('settings.json.bak-*')])
        for relative in set(self.assets) - {differing}:
            self.assertEqual((self.home / relative).read_bytes(), refresh.embedded_resource(relative))
        after = self.snapshot()
        rest = {k: v for k, v in after.items() if k != differing and not k.startswith('mod-backups')}
        self.assertEqual(rest, {k: v for k, v in before.items() if k != differing})

    def test_only_layout_installs_only_the_layout(self):
        code, out, err = self.call('--only', 'layout')
        self.assertEqual((code, err), (0, ''))
        self.assertEqual((self.home / 'layouts/my-green.json').read_bytes(), refresh.embedded_resource('layouts/my-green.json'))
        self.assertFalse((self.home / 'themes').exists())
        self.assertFalse((self.home / 'settings.json').exists())
        self.assertFalse((self.home / 'mods/tabs-green').exists())
        self.assertIn('created', out)

    def test_only_themes_and_settings_select_their_own_files(self):
        code, out, err = self.call('--only', 'themes')
        self.assertEqual((code, err), (0, ''))
        for theme in ('verde-neon-cyber.json', 'verde-neon-elegant.json'):
            relative = f'themes/{theme}'
            self.assertEqual((self.home / relative).read_bytes(), refresh.embedded_resource(relative))
        self.assertFalse((self.home / 'layouts/my-green.json').exists())
        self.assertFalse((self.home / 'settings.json').exists())
        code, out, err = self.call('--only', 'settings')
        self.assertEqual((code, err), (0, ''))
        self.assertEqual((self.home / 'settings.json').read_bytes(), refresh.embedded_resource('settings.json'))
        self.assertFalse((self.home / 'layouts/my-green.json').exists())


class RefreshEditorAsset(unittest.TestCase):
    """The editor mod is ours, not a clone: it ships in the bundle and installs
    like any other bundled asset, on a home that has no mods/ directory yet.

    The three files install at their relative paths; main.test.mjs never
    leaves the checkout. Hand edits are reported and replaced only with --force.
    """

    root = Path(__file__).resolve().parents[1]
    editor = ('mods/editor-green/main.js', 'mods/editor-green/mod.json', 'mods/editor-green/index.js')

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)  # no mods/: --only editor must work without it
        self.rules = {'tabs': [('const old = 1;', 'const updated = 1;', 1)]}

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

    def backup_names(self):
        return sorted(p.name for p in (self.home / 'mod-backups').iterdir()) if (self.home / 'mod-backups').exists() else []

    def test_only_editor_creates_the_three_files_byte_equal_on_a_home_without_mods(self):
        before = self.snapshot()
        self.assertEqual(before, {}, 'the throwaway home starts empty')
        code, out, err = self.call('--only', 'editor')
        self.assertEqual((code, err), (0, ''), out)
        for relative in self.editor:
            self.assertEqual((self.home / relative).read_bytes(), refresh.embedded_resource(relative), relative)
            self.assertIn(relative, out)
        self.assertIn('created', out)

    def test_main_test_mjs_is_never_installed(self):
        code, out, err = self.call('--only', 'editor')
        self.assertEqual((code, err), (0, ''), out)
        self.assertFalse((self.home / 'mods/editor-green/main.test.mjs').exists())
        # One already in the home is the person's: untouched by the installer.
        test = self.put('mods/editor-green/main.test.mjs', b'// hand kept\n')
        before = self.snapshot()
        code, out, err = self.call('--only', 'editor')
        self.assertEqual((code, err), (0, ''), out)
        self.assertEqual(test.read_bytes(), b'// hand kept\n')
        self.assertEqual(self.snapshot(), before)

    def test_a_second_run_reports_up_to_date_and_writes_nothing(self):
        self.assertEqual(self.call('--only', 'editor')[0], 0)
        before = self.snapshot()
        code, out, err = self.call('--only', 'editor')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('already matches', out)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.backup_names(), [])

    def test_a_hand_edited_main_js_is_reported_and_left_alone(self):
        self.assertEqual(self.call('--only', 'editor')[0], 0)
        edited = self.put('mods/editor-green/main.js', b'// hand edited\n')
        before = self.snapshot()
        code, out, err = self.call('--only', 'editor')
        self.assertEqual((code, err), (1, ''), out)
        self.assertIn('mods/editor-green/main.js', out)
        self.assertIn('--force', out)
        self.assertEqual(edited.read_bytes(), b'// hand edited\n')
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.backup_names(), [])
        # --dry-run reports the same refusal without touching anything at all.
        code, out, err = self.call('--only', 'editor', '--dry-run')
        self.assertEqual((code, err), (1, ''), out)
        self.assertIn('--force', out)
        self.assertEqual(self.snapshot(), before)

    def test_force_replaces_the_hand_edit_and_keeps_it_in_mod_backups(self):
        self.assertEqual(self.call('--only', 'editor')[0], 0)
        self.put('mods/editor-green/main.js', b'// hand edited\n')
        code, out, err = self.call('--only', 'editor', '--force')
        self.assertEqual((code, err), (0, ''), out)
        self.assertEqual((self.home / 'mods/editor-green/main.js').read_bytes(),
                         refresh.embedded_resource('mods/editor-green/main.js'))
        backs = list((self.home / 'mod-backups').glob('main.js.bak-*'))
        self.assertEqual([p.read_bytes() for p in backs], [b'// hand edited\n'])
        self.assertIn('previous kept as mod-backups/', out.replace('\\', '/'))
        # Everything identical again, so a plain rerun settles with no writes.
        before = self.snapshot()
        code, out, err = self.call('--only', 'editor')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('already matches', out)
        self.assertEqual(self.snapshot(), before)

    def test_the_only_choices_advertise_the_editor_group(self):
        import subprocess

        result = subprocess.run([sys.executable, '-B', str(self.root / 'refresh-mod-clones.py'), '--help'],
                                capture_output=True, text=True)
        self.assertEqual((result.returncode, result.stderr), (0, ''))
        flat = ' '.join(result.stdout.split())
        self.assertIn('--only {agents,better-files,editor,github,layout,settings,spaces,'
                      'tabs,themes,workspace-chrome,workspace-status}', flat)
        self.assertIn('asset group (layout, themes, settings, editor)', flat)
        self.assertIn('install the bundled layout, themes, settings and editor mod', flat)


class RefreshGithubPatches(unittest.TestCase):
    """The external mods/github/main.js gets the two local fixes in place, idempotently."""

    upstream = (
        'const remembered = (key) => key;\n'
        'const keep = (key, value) => {};\n'
        'const repoOf = (cwd, on) => [cwd, on];\n'
        'function follow(space) {\n'
        '  const cwd = space.folder;\n'
        '  const on = space.machine;\n'
        '  if (!cwd || on) return;\n'
        '  const repos = remembered("repos");\n'
        '  keep("repos", repos);\n'
        '  const spaces = remembered("spaces");\n'
        '  keep("spaces", spaces);\n'
        '  return repoOf(cwd, on);\n'
        '}\n'
    ).encode('utf-8')

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.mods = self.home / 'mods'
        self.mods.mkdir()
        self.rules = {'tabs': [('const old = 1;', 'const updated = 1;', 1)]}
        for name in self.rules:
            (self.mods / name).mkdir()
            (self.mods / name / 'main.js').write_bytes(b'const old = 1;\r\n')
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

    def backup_names(self):
        return sorted(p.name for p in (self.home / 'mod-backups').iterdir()) if (self.home / 'mod-backups').exists() else []

    def test_a_fresh_upstream_copy_is_patched_in_place_and_backed_up(self):
        main = self.put('mods/github/main.js', self.upstream)
        code, out, err = self.call('--only', 'github')
        self.assertEqual((code, err), (0, ''), out)
        patched = main.read_bytes()
        self.assertNotIn(b'if (!cwd || on) return;', patched)
        self.assertIn(b'repoOf reads it through `on`', patched)
        self.assertNotIn(b'remembered("repos")', patched)
        self.assertIn(b'remembered("github.repos")', patched)
        self.assertNotIn(b'remembered("spaces")', patched)
        self.assertIn(b'remembered("github.spaces")', patched)
        self.assertNotIn(b'keep("repos",', patched)
        self.assertIn(b'keep("github.repos",', patched)
        self.assertNotIn(b'keep("spaces",', patched)
        self.assertIn(b'keep("github.spaces",', patched)
        self.assertIn('patched', out)
        self.assertIn('previous kept as mod-backups/', out.replace('\\', '/'))
        self.assertIn('mods/github/main.js', out)
        backups = self.backup_names()
        self.assertIn('main.js.bak-', backups[0])
        self.assertEqual((self.home / 'mod-backups' / backups[0]).read_bytes(), self.upstream)

    def test_a_second_run_reports_up_to_date_and_writes_nothing(self):
        main = self.put('mods/github/main.js', self.upstream)
        self.assertEqual(self.call('--only', 'github')[0], 0)
        inode = main.stat().st_ino
        before = self.snapshot()
        code, out, err = self.call('--only', 'github')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('up to date', out)
        self.assertNotIn('patched\n', out)
        self.assertEqual(main.stat().st_ino, inode)
        self.assertEqual(len(self.backup_names()), 1)
        self.assertEqual(self.snapshot(), before)

    def test_an_upstream_pr6_merge_fixes_follow_but_the_keys_still_get_patched(self):
        # PR #6 lands with its own wording: no `|| on`, no local comment. That fixes
        # `follow()` for good, so its patch is reported as already there while the four
        # localStorage keys (a separate upstream change) still get applied.
        fixed = self.upstream.replace(b'if (!cwd || on) return;', b'if (!cwd) return;')
        main = self.put('mods/github/main.js', fixed)
        code, out, err = self.call('--only', 'github')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('patch follow (PR #6)', out)
        self.assertIn('follow (PR #6)         already there', out)
        self.assertNotIn(b'remembered("repos")', main.read_bytes())
        self.assertTrue([n for n in self.backup_names() if n.startswith('main.js.bak-')])

    def test_an_unrecognised_shape_warns_without_writing_or_failing_the_run(self):
        # The panel was restructured upstream: none of the patch shapes match any more.
        left = self.upstream.replace(b'if (!cwd || on) return;', b'if (!cwd) { return false; }') \
            .replace(b'remembered("repos")', b'vault("repos")') \
            .replace(b'remembered("spaces")', b'vault("spaces")') \
            .replace(b'keep("repos",', b'store("repos",') \
            .replace(b'keep("spaces",', b'store("spaces",')
        main = self.put('mods/github/main.js', left)
        before = self.snapshot()
        code, out, err = self.call('--only', 'github')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('warning', out)
        self.assertIn('left as is', out)
        self.assertIn('follow (PR #6)', out)
        self.assertIn('remembered("spaces")', out)
        self.assertEqual(main.read_bytes(), left)
        self.assertEqual(self.backup_names(), [])
        self.assertEqual(self.snapshot(), before)

    def test_a_mod_not_installed_is_reported_and_keeps_exit_0(self):
        before = self.snapshot()
        code, out, err = self.call('--only', 'github')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('not installed', out)
        self.assertEqual(self.snapshot(), before)

    def test_dry_run_reports_every_decision_and_writes_nothing(self):
        main = self.put('mods/github/main.js', self.upstream)
        before = self.snapshot()
        code, out, err = self.call('--only', 'github', '--dry-run')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('mods/github/main.js', out)
        self.assertIn('would patch', out)
        self.assertIn('follow (PR #6)', out)
        self.assertEqual(main.read_bytes(), self.upstream)
        self.assertEqual(self.backup_names(), [])
        self.assertEqual(self.snapshot(), before)

    def test_only_github_leaves_the_clones_alone(self):
        self.put('mods/tabs-green/main.js', b'const updated = 1;\r\n')
        self.put('mods/github/main.js', self.upstream)
        code, out, err = self.call('--only', 'github')
        self.assertEqual((code, err), (0, ''), out)
        self.assertEqual((self.home / 'mods/tabs-green/main.js').read_bytes(), b'const updated = 1;\r\n')
        self.assertEqual(list((self.home / 'mod-backups').glob('main.js.bak-*'))[-1].parent.name, 'mod-backups')
        self.assertTrue(all('.bak-' in n for n in self.backup_names()))

    def test_a_plain_run_includes_the_github_file(self):
        self.put('mods/github/main.js', self.upstream)
        code, out, err = self.call()
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('mods/github/main.js', out)
        self.assertIn('remembered("github.repos")', (self.home / 'mods/github/main.js').read_bytes().decode('utf-8'))

    def test_a_refused_clone_leaves_the_external_patches_alone(self):
        # A refusal means the home is left as it was: the third-party patches ride the
        # same transaction, so nothing is half-updated. `--only better-files` still
        # installs on its own, because then no clone can fail.
        (self.home / 'mods/tabs/main.js').write_bytes(b'drifted upstream, no anchor\n')
        self.put('mods/github/main.js', self.upstream)
        before = (self.home / 'mods/github/main.js').read_bytes()
        code, out, err = self.call()
        self.assertEqual((code, err), (1, ''), out)
        self.assertIn('refused', out)
        self.assertEqual((self.home / 'mods/github/main.js').read_bytes(), before)


class RefreshBetterFilesPatches(unittest.TestCase):
    """The downloaded better-files tree gets its Edit button in place, idempotently.

    The fixtures are excerpts of upstream (munza/herdr-mods, Apache-2.0):
    only the anchor regions refresh-mod-clones.py touches, nothing vendored.
    The click that opens the read-only preview in the centre pane stays exactly
    as it is; the patch adds only the Edit button that opens editor-green, and
    the `run` name the button needs joins the herdr import — version
    independently: whatever list of names the installed file already imports,
    `run` lands in it sorted, because an exact name list is a version trap (the
    user's 1.5.1 install imports a different set than upstream 1.7.0 did).
    """

    root = Path(__file__).resolve().parents[1]
    fixture = root / 'tests/fixtures/better-files/viewer.excerpt.js'
    menu_fixture = root / 'tests/fixtures/better-files/context-menu.excerpt.js'
    fixture_1_5_1 = root / 'tests/fixtures/better-files/viewer-1.5.1.excerpt.js'
    anchor = '      .when(editors.length > 0, (el) =>'
    open_tab = '        { id: "open-tab", label: "Open in new tab", run: (cx) => this.openInNewTab(file, cx) },'

    @classmethod
    def setUpClass(cls):
        cls.upstream = cls.fixture.read_bytes()
        cls.menu_upstream = cls.menu_fixture.read_bytes()
        cls.upstream_1_5_1 = cls.fixture_1_5_1.read_bytes()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.mods = self.home / 'mods'
        self.mods.mkdir()
        self.rules = {'tabs': [('const old = 1;', 'const updated = 1;', 1)]}
        for name in self.rules:
            (self.mods / name).mkdir()
            (self.mods / name / 'main.js').write_bytes(b'const old = 1;\r\n')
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

    def backup_names(self):
        return sorted(p.name for p in (self.home / 'mod-backups').iterdir()) if (self.home / 'mod-backups').exists() else []

    def test_a_pristine_viewer_is_patched_once_and_the_preview_stays(self):
        viewer = self.put('mods/better-files/views/viewer.js', self.upstream)
        code, out, err = self.call('--only', 'better-files')
        self.assertEqual((code, err), (0, ''), out)
        text = viewer.read_bytes().decode('utf-8')
        self.assertIn('readTextFile, run, setShared, shared, theme, window } from "herdr";', text)
        self.assertNotIn('readTextFile, setShared, shared, theme, window } from "herdr";', text)
        self.assertEqual(self.anchor in text, True)
        self.assertEqual(text.count(self.anchor), 1)  # the original anchor, still exactly once
        self.assertIn('id: "viewer-edit",', text)
        self.assertIn('mod: "editor-green",', text)
        # The click handler that opens the read-only preview is byte for byte upstream's.
        self.assertIn('run("files.preview", { path: file.path })', text)
        # The button goes before the preview bar's editors list, not inside it.
        self.assertLess(text.index('id: "viewer-edit",'), text.rindex(self.anchor))
        self.assertIn('patched', out)
        self.assertIn('previous kept as mod-backups/', out.replace('\\', '/'))
        self.assertIn('mods/better-files/views/viewer.js', out)
        backups = [n for n in self.backup_names() if n.startswith('viewer.js.bak-')]
        self.assertEqual(backups[0] and (self.home / 'mod-backups' / backups[0]).read_bytes(), self.upstream)

    def test_a_second_run_reports_up_to_date_and_writes_nothing(self):
        viewer = self.put('mods/better-files/views/viewer.js', self.upstream)
        self.assertEqual(self.call('--only', 'better-files')[0], 0)
        patched = viewer.read_bytes()
        inode = viewer.stat().st_ino
        before = self.snapshot()
        code, out, err = self.call('--only', 'better-files')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('up to date', out)
        self.assertNotIn('patched\n', out)
        self.assertEqual(viewer.stat().st_ino, inode)
        self.assertEqual(viewer.read_bytes(), patched)
        self.assertEqual(self.snapshot(), before)

    def test_a_not_installed_better_files_is_optional_and_keeps_exit_0(self):
        before = self.snapshot()
        code, out, err = self.call('--only', 'better-files')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('not installed', out)
        self.assertEqual(self.snapshot(), before)

    def test_a_viewer_with_the_1_5_1_import_shape_patches_too(self):
        # The user's install (better-files 1.5.1) imports a different set of names
        # than upstream 1.7.0, which is exactly why the old exact-name-list rule
        # refused their file: `run` must join whatever list the file already has.
        viewer = self.put('mods/better-files/views/viewer.js', self.upstream_1_5_1)
        code, out, err = self.call('--only', 'better-files')
        self.assertEqual((code, err), (0, ''), out)
        text = viewer.read_bytes().decode('utf-8')
        self.assertIn('appHome, exec, focused, layout, panes, readTextFile, run, '
                      'setShared, shared, theme } from "herdr";', text)
        self.assertNotIn('appHome, exec, focused, layout, panes, readTextFile, '
                         'setShared, shared, theme } from "herdr";', text)
        self.assertEqual(self.anchor in text, True)
        self.assertEqual(text.count(self.anchor), 1)  # the original anchor, still exactly once
        self.assertIn('id: "viewer-edit",', text)
        # The button goes before the preview bar's editors list, not inside it.
        self.assertLess(text.index('id: "viewer-edit",'), text.rindex(self.anchor))
        self.assertIn('patched', out)

    def test_a_second_run_on_the_1_5_1_shape_reports_already_there_and_writes_nothing(self):
        viewer = self.put('mods/better-files/views/viewer.js', self.upstream_1_5_1)
        self.assertEqual(self.call('--only', 'better-files')[0], 0)
        patched = viewer.read_bytes()
        before = self.snapshot()
        code, out, err = self.call('--only', 'better-files')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('run import', out)
        self.assertIn('already there', out)
        self.assertIn('up to date', out)
        self.assertNotIn('patched\n', out)
        self.assertEqual(viewer.read_bytes(), patched)  # byte-identical
        self.assertEqual(self.snapshot(), before)

    def test_an_import_that_already_has_run_reports_already_there_and_leaves_the_line_alone(self):
        # A file patched on a previous install (or by hand): `run` is already in
        # the import list, so the import rule reports it instead of sorting the
        # same list again; only the button patch still has something to do.
        already = self.upstream_1_5_1.replace(
            b'import { appHome, exec, focused, layout, panes, readTextFile, setShared, shared, theme } from "herdr";',
            b'import { appHome, exec, focused, layout, panes, readTextFile, run, setShared, shared, theme } from "herdr";')
        self.assertNotEqual(already, self.upstream_1_5_1)
        viewer = self.put('mods/better-files/views/viewer.js', already)
        code, out, err = self.call('--only', 'better-files')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('already there', out)
        text = viewer.read_bytes().decode('utf-8')
        self.assertIn('appHome, exec, focused, layout, panes, readTextFile, run, '
                      'setShared, shared, theme } from "herdr";', text)  # untouched
        self.assertIn('id: "viewer-edit",', text)  # the button still applies

    def test_a_crlf_viewer_adds_run_and_keeps_its_line_endings(self):
        crlf = self.upstream_1_5_1.replace(b'\n', b'\r\n')
        viewer = self.put('mods/better-files/views/viewer.js', crlf)
        code, out, err = self.call('--only', 'better-files')
        self.assertEqual((code, err), (0, ''), out)
        data = viewer.read_bytes()
        self.assertNotIn(b'\n', data.replace(b'\r\n', b''))  # nothing turned the file into LF
        self.assertIn(b'panes, readTextFile, run, setShared, shared, theme } from "herdr";\r\n', data)

    def test_a_viewer_without_a_herdr_import_warns_and_stays_byte_identical(self):
        # A shape the script does not know: no `import { … } from "herdr";` line
        # to add `run` to. The file is left alone, the rule is named and the run
        # keeps exit 0, because the mod is optional.
        stripped = self.upstream_1_5_1.replace(
            b'import { appHome, exec, focused, layout, panes, readTextFile, setShared, shared, theme } from "herdr";\n',
            b'')
        self.assertNotEqual(stripped, self.upstream_1_5_1)
        viewer = self.put('mods/better-files/views/viewer.js', stripped)
        before = self.snapshot()
        code, out, err = self.call('--only', 'better-files')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn("patch 'run import' no longer matches", out)
        self.assertIn('left as is', out)
        self.assertEqual(viewer.read_bytes(), stripped)  # byte-identical: nothing written
        self.assertEqual(self.backup_names(), [])
        self.assertEqual(self.snapshot(), before)

    def test_a_changed_anchor_warns_and_leaves_the_file_byte_identical(self):
        # Upstream restructured the action bar: the anchor is gone. The file is
        # not ours to guess, so nothing is written and the run keeps exit 0.
        tampered = self.upstream.replace(b'.when(editors.length > 0, (el) =>',
                                         b'.when(editors.length, (el) =>')
        self.assertNotEqual(tampered, self.upstream)
        viewer = self.put('mods/better-files/views/viewer.js', tampered)
        before = self.snapshot()
        code, out, err = self.call('--only', 'better-files')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('warning', out)
        self.assertIn("patch 'Edit button' no longer matches", out)
        self.assertIn('left as is', out)
        self.assertEqual(viewer.read_bytes(), tampered)  # byte-identical: not even the import got patched
        self.assertEqual(self.backup_names(), [])
        self.assertEqual(self.snapshot(), before)

    def test_only_better_files_leaves_the_clones_alone(self):
        self.put('mods/tabs-green/main.js', b'const updated = 1;\r\n')
        self.put('mods/better-files/views/viewer.js', self.upstream)
        code, out, err = self.call('--only', 'better-files')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('readTextFile, run, setShared',
                      (self.home / 'mods/better-files/views/viewer.js').read_bytes().decode('utf-8'))
        self.assertNotIn('run', (self.home / 'mods/tabs-green/main.js').read_bytes().decode('utf-8'))
        self.assertEqual((self.home / 'mods/tabs-green/main.js').read_bytes(), b'const updated = 1;\r\n')

    def test_a_plain_run_applies_it_too(self):
        self.put('mods/better-files/views/viewer.js', self.upstream)
        code, out, err = self.call()
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('mods/better-files/views/viewer.js', out)
        self.assertIn('readTextFile, run, setShared',
                      (self.home / 'mods/better-files/views/viewer.js').read_bytes().decode('utf-8'))

    def test_a_plain_run_defers_the_patch_when_a_clone_refused(self):
        # The refusal means "leave the home as it was"; the third-party patch is part of
        # the same run, so it waits. `--only better-files` installs it on its own.
        pristine = self.put('mods/better-files/views/viewer.js', self.upstream).read_bytes()
        (self.home / 'mods/tabs/main.js').write_bytes(b'drifted upstream, no anchor\n')
        code, out, err = self.call()
        self.assertEqual((code, err), (1, ''), out)
        self.assertIn('refused', out)
        self.assertEqual((self.home / 'mods/better-files/views/viewer.js').read_bytes(), pristine)
        code, out, err = self.call('--only', 'better-files')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('id: "viewer-edit",',
                      (self.home / 'mods/better-files/views/viewer.js').read_bytes().decode('utf-8'))

    def test_dry_run_reports_would_patch_and_writes_nothing(self):
        viewer = self.put('mods/better-files/views/viewer.js', self.upstream)
        before = self.snapshot()
        code, out, err = self.call('--only', 'better-files', '--dry-run')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('would patch', out)
        self.assertIn('would apply', out)
        self.assertEqual(viewer.read_bytes(), self.upstream)
        self.assertEqual(self.backup_names(), [])
        self.assertEqual(self.snapshot(), before)

    def test_the_searches_are_ascii_and_unique_in_their_excerpt(self):
        excerpts = {'mods/better-files/views/viewer.js': self.upstream,
                    'mods/better-files/views/context-menu.js': self.menu_upstream}
        for rel, patches in refresh.EXTERNAL_MODS['better-files']['files']:
            text = excerpts[str(rel)].decode('utf-8')
            for patch in patches:
                if isinstance(patch, refresh.HerdrImportPatch):
                    self.assertTrue(patch.import_name.isascii(), patch.name)
                    continue
                name, search, _replace, expected, _markers = patch
                self.assertTrue(search.isascii(), name)
                self.assertEqual(text.count(search), expected, name)

    # --- the right-click menu (views/context-menu.js) -----------------------

    def test_a_pristine_context_menu_gets_the_edit_entry_once_and_still_parses(self):
        # The row's right-click menu gains the same action the preview bar has:
        # `run` joins the herdr import, and after `open-tab` sits the `edit`
        # entry (once), while the entries upstream ships stay byte for byte.
        menu = self.put('mods/better-files/views/context-menu.js', self.menu_upstream)
        code, out, err = self.call('--only', 'better-files')
        self.assertEqual((code, err), (0, ''), out)
        text = menu.read_bytes().decode('utf-8')
        self.assertIn('import { run, shared, theme } from "herdr";', text)
        self.assertNotIn('import { shared, theme } from "herdr";', text)
        self.assertEqual(text.count(self.open_tab), 1)
        self.assertEqual(text.count('id: "edit",'), 1)
        self.assertIn('label: "Edit",', text)
        self.assertIn('mod: "editor-green",', text)
        self.assertIn('on: file.on ?? null', text)
        self.assertIn('run("tab.new", {', text)
        self.assertLess(text.index(self.open_tab), text.index('id: "edit",'))
        self.assertIn('patched', out)
        self.assertIn('previous kept as mod-backups/', out.replace('\\', '/'))
        self.assertIn('mods/better-files/views/context-menu.js', out)
        backups = [n for n in self.backup_names() if n.startswith('context-menu.js.bak-')]
        self.assertEqual(backups[0] and (self.home / 'mod-backups' / backups[0]).read_bytes(), self.menu_upstream)

    @unittest.skipUnless(shutil.which('node'), 'needs node to check the patched file parses')
    def test_the_patched_context_menu_is_valid_esm(self):
        menu = self.put('mods/better-files/views/context-menu.js', self.menu_upstream)
        self.assertEqual(self.call('--only', 'better-files')[0], 0)
        text = menu.read_bytes().decode('utf-8')
        ok, how = refresh.syntax_ok(text)  # node --input-type=module --check on the text
        self.assertEqual((ok, how), (True, 'node --check'))

    def test_a_second_run_reports_already_there_for_both_files_and_writes_nothing(self):
        viewer = self.put('mods/better-files/views/viewer.js', self.upstream)
        menu = self.put('mods/better-files/views/context-menu.js', self.menu_upstream)
        self.assertEqual(self.call('--only', 'better-files')[0], 0)
        before = {path: (path.stat().st_ino, path.read_bytes()) for path in (viewer, menu)}
        backups = len(self.backup_names())
        code, out, err = self.call('--only', 'better-files')
        self.assertEqual((code, err), (0, ''), out)
        self.assertEqual(out.count('up to date (nothing written)'), 2)
        self.assertEqual(out.count('already there'), 4)
        self.assertNotIn('patched\n', out)
        self.assertEqual({path: (path.stat().st_ino, path.read_bytes()) for path in (viewer, menu)}, before)
        self.assertEqual(len(self.backup_names()), backups)

    def test_a_context_menu_whose_herdr_import_has_other_names_patches_too(self):
        # A 1.5.1-shaped context-menu.js: its herdr import lists a different set
        # of names than upstream 1.7.0. The typed rule does not pin a list; it
        # puts `run` into whatever list the file already has — that is why only
        # the typed import rule is needed here, no name-list patch at all.
        older_import = b'import { appHome, exec, focused, layout, panes, setShared, shared, theme } from "herdr";'
        older = self.menu_upstream.replace(b'import { shared, theme } from "herdr";', older_import)
        self.assertNotEqual(older, self.menu_upstream)
        menu = self.put('mods/better-files/views/context-menu.js', older)
        code, out, err = self.call('--only', 'better-files')
        self.assertEqual((code, err), (0, ''), out)
        text = menu.read_bytes().decode('utf-8')
        self.assertIn('import { appHome, exec, focused, layout, panes, run, '
                      'setShared, shared, theme } from "herdr";', text)
        self.assertNotIn(older_import.decode('utf-8'), text)
        self.assertEqual(text.count(self.open_tab), 1)
        self.assertEqual(text.count('id: "edit",'), 1)
        self.assertIn('patched', out)

    def test_a_missing_viewer_file_warns_and_the_context_menu_still_gets_patched(self):
        # better-files 1.7.0 ships both files, but an installed mod may be an
        # older version that ships fewer: the absent file is a warning for that
        # file — not a failed run — and the file the mod does have is patched.
        menu = self.put('mods/better-files/views/context-menu.js', self.menu_upstream)
        code, out, err = self.call('--only', 'better-files')
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('views/viewer.js', out)
        self.assertIn('not in the installed mod', out)
        self.assertIn('warning', out)
        self.assertNotIn('not installed', out)
        self.assertFalse((self.home / 'mods/better-files/views/viewer.js').exists())
        text = menu.read_bytes().decode('utf-8')
        self.assertIn('id: "edit",', text)
        self.assertIn('run, shared, theme } from "herdr";', text)

class RefreshInstallRecheck(unittest.TestCase):
    """Herdr writes into its mods while this runs; the pre-install re-check compares bytes only."""

    root = Path(__file__).resolve().parents[1]
    fixture = root / 'tests/fixtures/herdr-v0.1.16'
    flags = ('--only', 'agents', '--only', 'tabs')

    def build_home(self, directory):
        home = Path(directory) / 'home'
        (home / 'layouts').mkdir(parents=True)
        (home / 'layouts/my-green.json').write_bytes(b'{"content":{"mod":"better-files"}}\n')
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
        for name in ('agents', 'tabs'):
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
                home, lambda _home: [herdr_chmods(home / 'mods' / f'{name}-green') for name in ('agents', 'tabs')])
            self.assertTrue(fired)
            self.assertEqual((code, err), (0, ''), out)
            self.assertNotIn('clone changed since planning', out)
            self.assertRegex(out, r'refreshed\s+2')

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
            self.assertTrue((home / 'mods/agents-green/main.js').read_bytes().endswith(b'// local tweak\n'))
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
        (home / 'layouts/my-green.json').write_bytes(b'{"content":{"mod":"better-files"}}\n')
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
        flags = ('--only', 'agents', '--only', 'tabs')
        with tempfile.TemporaryDirectory() as directory:
            home = self.build_home(directory)
            self.assertEqual(self.run_refresh(home, *flags).returncode, 0)
            self.chmod_tree(home / 'mods/tabs-green', 0o644, 0o755)
            self.chmod_tree(home / 'mods/tabs', 0o600, 0o700)
            before = self.snapshot(home)
            for options in (('--dry-run',), ()):
                result = self.run_refresh(home, *flags, *options)
                self.assertEqual((result.returncode, result.stderr), (0, ''), result.stdout)
                self.assertIn('already matches 2', result.stdout)
                self.assertEqual(self.snapshot(home), before)
            self.assertEqual((home / 'mods/tabs-green/empty.txt').read_bytes(), b'')
            self.assertEqual((home / 'mods/tabs-green/nested/a.txt').read_bytes(), b'a\n')
            self.assertFalse((home / 'mod-backups').exists())

    def test_mode_drift_does_not_hide_real_content_drift(self):
        flags = ('--only', 'agents', '--only', 'tabs')
        with tempfile.TemporaryDirectory() as directory:
            home = self.build_home(directory)
            self.assertEqual(self.run_refresh(home, *flags).returncode, 0)
            self.chmod_tree(home / 'mods/tabs-green', 0o700, 0o700)
            inode = (home / 'mods/tabs-green').stat().st_ino
            edited = home / 'mods/agents-green/gentle-shell.svg'
            edited.write_bytes(b'// locally edited\n')
            result = self.run_refresh(home, *flags)
            self.assertEqual((result.returncode, result.stderr), (0, ''), result.stdout)
            self.assertIn('refreshed       1', result.stdout)
            self.assertIn('already matches 1', result.stdout)
            self.assertEqual((home / 'mods/tabs-green').stat().st_ino, inode)
            self.assertEqual(edited.read_bytes(), refresh.EXTRA_FILES['agents']['gentle-shell.svg'].encode('utf-8'))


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


    def prepare_layout(self, home):
        paths = {'layouts/my-green.json': b'{"children":[{"id":"files","content":{"mod":"better-files"}}]}\n',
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

    def test_herdr_generated_files_in_a_clone_do_not_block_a_refresh(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            self.prepare_layout(home)
            flags = ('--only', 'agents', '--only', 'tabs')
            self.assertEqual(self.run_refresh(home, *flags).returncode, 0)
            generated = [home / 'mods/tabs-green/gpui-kit.d.ts', home / 'mods/tabs-green/jsconfig.json']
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
            self.prepare_layout(home)
            flags = ('--only', 'agents', '--only', 'tabs')
            self.assertEqual(self.run_refresh(home, *flags).returncode, 0)
            (home / 'mods/tabs-green/notes.txt').write_bytes(b'mine\n')
            result = self.run_refresh(home, *flags)
            self.assertEqual((result.returncode, result.stderr), (1, ''), result.stdout)
            self.assertIn('files this run would drop', result.stdout)

    def test_embedded_resources_keep_installed_crlf_when_content_matches(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            self.prepare_layout(home)
            flags = ('--only', 'agents', '--only', 'tabs')
            result = self.run_refresh(home, *flags)
            self.assertEqual((result.returncode, result.stderr), (0, ''), result.stdout)
            files = [home / 'mods/agents-green/activity-probe.js']
            for file in files:
                file.write_bytes(file.read_bytes().replace(b'\n', b'\r\n'))
            def snapshot():
                return {p.relative_to(home): (p.stat().st_ino, p.stat().st_mtime_ns,
                        p.read_bytes() if p.is_file() else None) for p in home.rglob('*')}
            before = snapshot()
            for options in (('--dry-run',), ()):
                result = self.run_refresh(home, *flags, *options)
                self.assertEqual((result.returncode, result.stderr), (0, ''), result.stdout)
                self.assertEqual(result.stdout.count('already matches (nothing written)'), 2, result.stdout)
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
            protected = self.prepare_layout(home)
            flags = ['--only', 'agents', '--only', 'tabs']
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
            for name, files in {'agents-green': ['main.js', 'activity-probe.js'], 'tabs-green': ['main.js']}.items():
                for file in files:
                    source = (self.root / 'mods' / name / file).read_bytes().replace(b'\r\n', b'\n')
                    result = (home / 'mods' / name / file).read_bytes().replace(b'\r\n', b'\n')
                    self.assertEqual(result, source)
            for relative, contents in protected.items():
                self.assertEqual((home / relative).read_bytes(), contents)
            self.assertEqual(list(isolated.iterdir()), [standalone])
            after = snapshot()
            repeat = run('--only', 'tabs')
            self.assertEqual((repeat.returncode, repeat.stderr), (0, ''), repeat.stdout)
            self.assertIn('already matches', repeat.stdout)
            self.assertEqual(snapshot(), after)


    def test_refresh_keeps_generated_files_when_a_clone_is_rewritten(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            self.prepare_layout(home)
            flags = ('--only', 'agents', '--only', 'tabs')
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
            self.prepare_layout(home)
            for name in ('agents', 'tabs'):
                for generated in ('gpui-kit.d.ts', 'herdr.d.ts', 'jsconfig.json'):
                    (home / 'mods' / name / generated).write_bytes(b'// Herdr generates this per installed mod\n')
            flags = ('--only', 'agents', '--only', 'tabs')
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
            self.prepare_layout(home)
            flags = ('--only', 'agents', '--only', 'tabs')
            self.assertEqual(self.run_refresh(home, *flags).returncode, 0)
            stubs = {home / 'mods/tabs-green/herdr.d.ts': b'// stub\r\n// no final newline',
                     home / 'mods/agents-green/gpui-kit.d.ts': b'{"agents":true}'}
            for path, data in stubs.items():
                path.write_bytes(data)
            expected = {path: path.read_bytes() for path in stubs}
            for mod in ('tabs', 'agents'):
                source = home / 'mods' / mod / 'main.js'
                source.write_bytes(source.read_bytes() + b'\n// upstream addition\n')
            applied = self.run_refresh(home, *flags, '--no-backup')
            self.assertEqual((applied.returncode, applied.stderr), (0, ''), applied.stdout)
            self.assertIn('refreshed       2', applied.stdout)
            self.assertNotIn('previous kept', applied.stdout)
            self.assertEqual({path: path.read_bytes() for path in stubs}, expected)
            self.assertFalse((home / 'mod-backups').exists())

    def test_refusal_ignores_generated_but_names_other_extra_files(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            self.prepare_layout(home)
            flags = ('--only', 'agents', '--only', 'tabs')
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
            self.prepare_layout(home)
            flags = ('--only', 'agents', '--only', 'tabs')
            self.assertEqual(self.run_refresh(home, *flags).returncode, 0)
            for path in [home / 'mods/agents-green/activity-probe.js']:
                os.chmod(path, 0o777)
            def snapshot():
                return {p.relative_to(home): p.read_bytes() for p in home.rglob('*') if p.is_file()}
            before = snapshot()
            for options in (('--dry-run',), ()):
                result = self.run_refresh(home, *flags, *options)
                self.assertEqual((result.returncode, result.stderr), (0, ''), result.stdout)
                self.assertIn('already matches 2', result.stdout)
                self.assertEqual(snapshot(), before)
            self.assertFalse((home / 'mod-backups').exists())


class RefreshStatusBar(unittest.TestCase):
    """The bottom bar is the shipped `workspace-status` mod, cloned and given host metrics."""

    root = Path(__file__).resolve().parents[1]

    def layout_home(self, directory, mod):
        import json

        home = Path(directory)
        (home / 'layouts').mkdir(parents=True)
        node = {'id': 'status', 'type': 'block', 'content': {'mod': mod}, 'size': {'px': 28}}
        (home / 'layouts/my-green.json').write_bytes(json.dumps({'children': [node]}).encode('utf-8'))
        return home

    def test_layout_warns_when_the_status_block_still_uses_the_shipped_mod(self):
        with tempfile.TemporaryDirectory() as directory:
            problems = refresh.check_layout(self.layout_home(directory, 'workspace-status'))
            status = [note for note in problems if "'status'" in note]
            self.assertEqual(len(status), 1, problems)
            self.assertIn('workspace-status', status[0])
            self.assertIn('workspace-status-green', status[0])

    def test_layout_accepts_the_status_clone(self):
        with tempfile.TemporaryDirectory() as directory:
            problems = refresh.check_layout(self.layout_home(directory, 'workspace-status-green'))
            self.assertNotIn('status', ' '.join(problems))

    def test_bundled_layout_names_the_status_clone(self):
        import json

        data = json.loads(refresh.embedded_resource('layouts/my-green.json').decode('utf-8'))
        seen = {}

        def walk(node):
            if not isinstance(node, dict):
                return
            if node.get('id') and isinstance(node.get('content'), dict):
                seen[node['id']] = node['content'].get('mod')
            for child in node.get('children') or []:
                walk(child)

        walk(data)
        self.assertEqual(seen.get('status'), 'workspace-status-green')

    def shipped(self):
        return (self.root / 'tests/fixtures/herdr-v0.1.16/workspace-status.js').read_text(encoding='utf-8')

    def test_the_clone_patches_the_shipped_bar(self):
        text, _report, _sizes, _unknown = refresh.patch_base(self.shipped(), 'workspace-status')
        self.assertIn('bg(t.surface)', text)
        self.assertNotIn('bg(t.chrome)', text)
        self.assertIn('class WorkspaceStatusGreen', text)
        self.assertIn('.child(this.figures(t))', text)
        self.assertIn('label("folder", where)', text)
        self.assertIn('const PROBE = "', text)

    def test_the_clone_carries_the_probe_source_inline(self):
        # The probe's text travels inside the mod (PROBE), byte for byte the same
        # the bundle embeds and the clone installs as metrics.py.
        import json
        import re

        text, _report, _sizes, _unknown = refresh.patch_base(self.shipped(), 'workspace-status')
        probe = re.search(r'^const PROBE = ("(?:[^"\\]|\\.)*");$', text, re.M)
        self.assertIsNotNone(probe, 'the generated clone has no PROBE constant')
        self.assertEqual(json.loads(probe.group(1)).encode('utf-8'),
                         refresh.embedded_resource('mods/workspace-status-green/metrics.py'))

    def test_the_clone_runs_the_probe_on_the_space_machine(self):
        # A space on another machine is measured, not skipped: `on` carries the
        # machine to exec and the early return is gone. One code path for local
        # and remote -- the source is inline either way, never a file path.
        text, _report, _sizes, _unknown = refresh.patch_base(self.shipped(), 'workspace-status')
        self.assertIn('if (space?.machine) options.on = space.machine;', text)
        self.assertNotIn('if (space?.machine) return;', text)
        self.assertIn('exec(python, ["-c", PROBE, space?.folder ?? ""], options)', text)
        self.assertNotIn('appHome', text)

    def test_the_reference_clone_is_what_the_script_generates(self):
        # The reference keeps the shipped mod's CRLF; the fixture is the LF copy of it.
        reference = (self.root / 'mods/workspace-status-green/main.js').read_text(encoding='utf-8')
        text, _report, _sizes, _unknown = refresh.patch_base(self.shipped(), 'workspace-status')
        self.assertEqual(text, reference.replace('\r\n', '\n'))

    def test_the_clone_installs_its_metrics_probe(self):
        probe = refresh.embedded_resource('mods/workspace-status-green/metrics.py')
        self.assertIn(b'disk', probe)

    @unittest.skipUnless(sys.platform.startswith('linux'), 'the probe reads /proc')
    def test_the_probe_reports_cpu_memory_and_disk_as_percentages(self):
        import json
        import subprocess

        probe = refresh.embedded_resource('mods/workspace-status-green/metrics.py')
        result = subprocess.run([sys.executable, '-c', probe.decode('utf-8')],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        figures = json.loads(result.stdout)
        for name in ('cpu', 'mem', 'disk'):
            self.assertIn(name, figures)
            self.assertTrue(0 <= figures[name] <= 100, f'{name}={figures[name]}')

    @unittest.skipUnless(sys.platform.startswith('linux'), 'the probe reads /proc')
    def test_the_probe_measures_the_disk_of_a_tilde_folder(self):
        # The mod passes the space's folder as written, which is `~/…` under home: a path
        # `shutil` cannot stat, so the bar would never have a Disk figure.
        import json
        import subprocess

        probe = refresh.embedded_resource('mods/workspace-status-green/metrics.py')
        with tempfile.TemporaryDirectory() as directory:
            os.mkdir(os.path.join(directory, 'space'))
            env = dict(os.environ, HOME=directory)
            result = subprocess.run([sys.executable, '-c', probe.decode('utf-8'), '~/space'],
                                    capture_output=True, text=True, timeout=30, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(result.stdout.splitlines()), 1)
            self.assertIsNotNone(json.loads(result.stdout)['disk'])

    def test_the_status_rules_are_exact_and_anchored_in_the_fixture(self):
        fixture = self.shipped()
        for search, _replace, expected in refresh.RULES['workspace-status']:
            needle = '\n'.join(search) if isinstance(search, list) else search
            self.assertNotEqual(expected, refresh.ANY)
            self.assertEqual(fixture.count(needle.replace('{{eol}}', '\n')), expected, needle)

    def test_the_agents_probe_keeps_its_0644_mode(self):
        import subprocess

        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            source = home / 'mods/agents/main.js'
            source.parent.mkdir(parents=True)
            source.write_bytes((self.root / 'tests/fixtures/herdr-v0.1.16/agents.js').read_bytes())
            result = subprocess.run([sys.executable, '-B', str(self.root / 'refresh-mod-clones.py'),
                                     '--home', str(home), '--no-color', '--only', 'agents'],
                                    capture_output=True, text=True)
            self.assertEqual((result.returncode, result.stderr), (0, ''), result.stdout)
            self.assertEqual((home / 'mods/agents-green/activity-probe.js').stat().st_mode & 0o777, 0o644)

    @unittest.skipUnless(sys.platform.startswith('linux'), 'the probe reads /proc')
    def test_the_probe_reports_a_disk_for_every_existing_folder_form(self):
        # The mod hands the probe the space folder as written (`~/x`) and an absolute path
        # unchanged: both must reach shutil. Only a path that truly does not exist is null.
        import json
        import subprocess

        probe = self.root / 'mods/workspace-status-green/metrics.py'
        with tempfile.TemporaryDirectory() as directory:
            os.mkdir(os.path.join(directory, 'space'))
            env = dict(os.environ, HOME=directory)
            forms = ('~', '~/space', os.path.join(directory, 'space'))
            for argument in forms:
                result = subprocess.run([sys.executable, str(probe), argument],
                                        capture_output=True, text=True, timeout=30, env=env)
                self.assertEqual((result.returncode, result.stderr), (0, ''), argument)
                self.assertEqual(len(result.stdout.splitlines()), 1, argument)
                disk = json.loads(result.stdout)['disk']
                self.assertTrue(isinstance(disk, float) and 0 <= disk <= 100, f'{argument}: disk={disk}')
            gone = subprocess.run([sys.executable, str(probe), os.path.join(directory, 'gone')],
                                  capture_output=True, text=True, timeout=30, env=env)
            self.assertIsNone(json.loads(gone.stdout)['disk'])

    # --- the clone's tick, driven through the stub harness -------------------
    # A chainable node that swallows any builder call and records its children,
    # so `figures(t)` can render without gpui-kit.
    STUB_NODE = textwrap.dedent('''
        const node = () => {
          const kids = [];
          const proxy = new Proxy(function() {}, {
            get: (_target, prop) => {
              if (prop === 'kids') return kids;
              if (prop === 'when') return (cond, fn) => { if (cond) fn(proxy); return proxy; };
              if (prop === 'child') return (kid) => { kids.push(kid); return proxy; };
              return () => proxy;
            },
          });
          return proxy;
        };
    ''')

    STUB_HERDR = textwrap.dedent('''
        import { readFileSync, writeFileSync } from 'node:fs';
        const steps = JSON.parse(process.env.STEPS ?? '[]');
        const statePath = process.env.STATE_PATH;
        let state = {};
        try { state = JSON.parse(readFileSync(statePath, 'utf8')); } catch {}
        let index = 0;
        export const calls = [];
        export const writes = [];
        export const exec = async (python, args, options = {}) => {
          calls.push({ python, on: options.on ?? null });
          const step = steps[index++];
          if (typeof step === 'undefined') throw new Error('exec ran out of steps');
          if (step === null) throw new Error('exec: command not found (' + python + ')');
          return step;
        };
        export const spaces = () => [{ active: true, machine: 'dev-machine', folder: '/tmp/space' }];
        export const shared = (key) => state[key];
        export const snapshot = () => state;
        export const setShared = (key, value) => {
          writes.push(key);
          state[key] = value;
          writeFileSync(statePath, JSON.stringify(state));
        };
    ''')

    def stub_home(self, directory):
        text, _report, _sizes, _unknown = refresh.patch_base(self.shipped(), 'workspace-status')
        root = Path(directory)
        for name, source in (
                ('gpui-kit', 'export class View {}\n' + self.STUB_NODE.replace('export const node;\n', '') +
                 'export const div = () => node();\nexport const svg = () => node();\n'),
                ('gpui-base', self.STUB_NODE.replace('export const node;\n', '') + 'export const h_flex = () => node();\n'),
                ('herdr', 'export const home = () => "/tmp/space";\n'
                 'export const agents = () => [];\n'
                 'export const theme = () => ({});\n'
                 'export const run = 0, keys = 0;\n'
                 'export const window = () => null;\n'
                 + self.STUB_HERDR)):
            (root / 'node_modules' / name).mkdir(parents=True)
            (root / 'node_modules' / name / 'index.js').write_text(source, encoding='utf-8')
        (root / 'package.json').write_text('{"type":"module"}', encoding='utf-8')
        (root / 'mod.mjs').write_text(text, encoding='utf-8')
        return root

    def run_tick(self, root, steps):
        import subprocess

        (root / 'probe.mjs').write_text(textwrap.dedent('''
            const { calls, writes, snapshot } = await import('herdr');
            const { default: viewClass } = await import('./mod.mjs');
            const view = Object.create(viewClass.prototype);
            view.load = snapshot()['status.load'] ?? null;
            const cx = { notified: 0, timer: { every: () => {} }, notify() { this.notified += 1; } };
            await view.refresh(cx);
            const texts = [];
            const walk = (kid) => {
              if (typeof kid === 'string') { texts.push(kid); return; }
              for (const inner of kid.kids ?? []) walk(inner);
            };
            walk(view.figures({ dim: 'dim', blocked: 'blocked' }));
            process.stdout.write(JSON.stringify({ execs: calls, writes, state: snapshot(), texts, notified: cx.notified }));
        '''), encoding='utf-8')
        result = subprocess.run(
            [shutil.which('node'), str(root / 'probe.mjs')], capture_output=True, text=True, timeout=60,
            env={**os.environ, 'STEPS': json.dumps(steps), 'STATE_PATH': str(root / 'state.json')})
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def figures_of(self, tick):
        return {'cpu': tick['state']['status.load']['cpu'],
                'mem': tick['state']['status.load']['mem'],
                'disk': tick['state']['status.load']['disk']}

    @unittest.skipUnless(shutil.which('node'), 'needs node to run the clone')
    def test_the_probe_falls_back_from_python3_to_python_and_caches_the_name(self):
        # The interpreter belongs to the space's machine, not to the app's window: the
        # cached name goes first, then python3 and python, deduplicated. A rejected
        # exec, a 127 code or an unparseable stdout move the tick to the next name.
        first = '{"cpu": 3.4, "mem": 21, "disk": 50}'
        second = '{"cpu": 4.4, "mem": 22, "disk": 51}'
        third = '{"cpu": 5.4, "mem": 23, "disk": 52}'
        with tempfile.TemporaryDirectory() as directory:
            root = self.stub_home(directory)
            # Tick 1, cold cache: python3 is rejected, python answers.
            tick = self.run_tick(root, [None, {'code': 0, 'stdout': first}])
            self.assertEqual(tick['execs'], [{'python': 'python3', 'on': 'dev-machine'},
                                             {'python': 'python', 'on': 'dev-machine'}])
            self.assertEqual(self.figures_of(tick), {'cpu': 3.4, 'mem': 21, 'disk': 50})
            self.assertEqual([text for text in tick['texts'] if text.endswith('%')], ['3%', '21%', '50%'])
            self.assertEqual(tick['state']['status.python'], 'python')
            self.assertEqual(tick['notified'], 1)
            # Tick 2: the cached name is asked directly, exactly one exec per tick.
            tick = self.run_tick(root, [{'code': 0, 'stdout': second}])
            self.assertEqual([call['python'] for call in tick['execs']], ['python'])
            self.assertEqual(self.figures_of(tick), {'cpu': 4.4, 'mem': 22, 'disk': 51})
            self.assertEqual(tick['writes'], ['status.load'])
            self.assertEqual(tick['notified'], 1)
            # Tick 3: the cached name answers 127, the fallback answers — and the
            # deduped order keeps `python` from being retried after its failure.
            tick = self.run_tick(root, [{'code': 127, 'stdout': ''}, {'code': 0, 'stdout': third}])
            self.assertEqual([call['python'] for call in tick['execs']], ['python', 'python3'])
            self.assertEqual(self.figures_of(tick), {'cpu': 5.4, 'mem': 23, 'disk': 52})
            self.assertEqual(tick['state']['status.python'], 'python3')
            self.assertEqual(tick['writes'], ['status.python', 'status.load'])
            self.assertEqual(tick['notified'], 1)

    @unittest.skipUnless(shutil.which('node'), 'needs node to run the clone')
    def test_a_tick_with_identical_figures_writes_and_notifies_nothing(self):
        # setShared("status.load", …) redraws every mod and cx.notify() again: a tick
        # whose figures match the ones already drawn costs no shared write and no redraw.
        figures = {'cpu': 3.4, 'mem': 21, 'disk': 50}
        with tempfile.TemporaryDirectory() as directory:
            root = self.stub_home(directory)
            (root / 'state.json').write_text(json.dumps({'status.python': 'python3',
                                                        'status.load': figures}), encoding='utf-8')
            before = (root / 'state.json').read_bytes()
            tick = self.run_tick(root, [{'code': 0, 'stdout': json.dumps(figures)}])
            self.assertEqual([call['python'] for call in tick['execs']], ['python3'])
            self.assertEqual(tick['writes'], [])
            self.assertEqual(tick['notified'], 0)
            self.assertEqual((root / 'state.json').read_bytes(), before)

    @unittest.skipUnless(shutil.which('node'), 'needs node to run the clone')
    def test_the_folder_shortener_respects_a_separator_boundary(self):
        # `home()` has no trailing slash, so `/home/ana-2` must not become `~-2`.
        import json
        import subprocess
        import textwrap

        text, _report, _sizes, _unknown = refresh.patch_base(self.shipped(), 'workspace-status')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, source in (
                    ('gpui-kit', 'export class View {}\nexport const div = 0, svg = 0;\n'),
                    ('gpui-base', 'export const h_flex = 0;\n'),
                    ('herdr', 'export const home = () => "/home/ana";\nexport const spaces = () => [];\n'
                              'export const agents = () => [];\nexport const theme = () => ({});\n'
                              'export const run = 0, window = 0, keys = 0, exec = 0;\n'
                              'export const shared = 0, setShared = 0;\n')):
                (root / 'node_modules' / name).mkdir(parents=True)
                (root / 'node_modules' / name / 'index.js').write_text(source, encoding='utf-8')
            (root / 'package.json').write_text('{"type":"module"}', encoding='utf-8')
            (root / 'mod.mjs').write_text(text, encoding='utf-8')
            (root / 'probe.mjs').write_text(textwrap.dedent("""
                const view = Object.create((await import('./mod.mjs')).default.prototype);
                process.stdout.write(JSON.stringify([
                  view.short({ folder: '/home/ana' }),
                  view.short({ folder: '/home/ana/x' }),
                  view.short({ folder: '/home/ana-2/x' }),
                ]));
            """), encoding='utf-8')
            result = subprocess.run([shutil.which('node'), str(root / 'probe.mjs')],
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), ['~', '~/x', '/home/ana-2/x'])

    def test_the_bar_reads_machine_load_branch_agents_folder_with_the_hint_last(self):
        # The left group in the order asked for; the spacer and the palette hint stay last,
        # so only the hint sits on the right.
        text, _report, _sizes, _unknown = refresh.patch_base(self.shipped(), 'workspace-status')
        order = [
            '.child(label(space?.machine ? "server" : "monitor"',
            '.child(this.figures(t))',
            'label("branch", space.branch)',
            'child(`${list.length} agents`)',
            'label("folder", where)',
            '.child(div().flex_1())',
            '.child(div().id("palette")',
        ]
        positions = [text.index(marker) for marker in order]
        self.assertEqual(positions, sorted(positions), [m for m in order])

    def test_the_bar_separates_its_groups_with_a_hairline(self):
        # Three rules: machine | load | branch + agents | folder. A group with nothing to
        # show takes its divider with it, so no rule is drawn twice in a row.
        text, _report, _sizes, _unknown = refresh.patch_base(self.shipped(), 'workspace-status')
        self.assertEqual(text.count('el => el.child(divider(t))'), 2)
        self.assertEqual(text.count('\n      .child(divider(t))\n'), 1)
        self.assertIn('const divider = (t) => div().w(1).h(12).flex_none().bg(t.border);', text)
        self.assertIn('if (!shown.length) return null;', text)
        # The group is gated on there being a figure at all: `.child(null)` would break the chain.
        self.assertIn('.when(this.hasFigures(), el => el.child(divider(t))', text)

    def test_the_clone_patches_a_base_whose_agents_line_moved(self):
        # The installed base of a newer app spells the agents block differently; the bar's
        # rules must not depend on that line, or the clone refuses and the bar goes stale.
        drifted = self.shipped().replace(
            '.child(h_flex().gap(6).items_center().child(div().size(6).rounded(3).bg(t.dim)).child(`${list.length} agents`)',
            '.child(h_flex().gap(7).items_center().child(div().size(7).rounded(4).bg(t.dim)).child(`${list.length} agents`)',
        ).replace('· ${needs} needs you', '· ${needs} need you')
        self.assertNotEqual(drifted, self.shipped())
        text, report, _sizes, _unknown = refresh.patch_base(drifted, 'workspace-status')
        self.assertTrue(all(hits == 1 for _search, _replace, hits in report), report)
        self.assertIn('gap(7)', text)          # the base's agents block rides inside untouched
        self.assertIn('need you', text)
        self.assertIn('label("folder", where)', text)


class RefreshDefaultPlan(unittest.TestCase):
    """A run with no --only plans every clone once.

    `agents` is both a RULES group and a canonical overlay mod on purpose, so the default
    name list must dedupe by name: two entries mean two plans for the same agents-green
    target, and the second staged copy hits File exists (17) after the first was written.
    """

    root = Path(__file__).resolve().parents[1]
    fixture = root / 'tests/fixtures/herdr-v0.1.16'

    def build_home(self, directory):
        home = Path(directory) / 'home'
        target = home / 'mods/agents/main.js'
        target.parent.mkdir(parents=True)
        target.write_bytes((self.fixture / 'agents.js').read_bytes())
        return home

    def test_a_default_run_plans_and_creates_agents_once(self):
        with tempfile.TemporaryDirectory() as directory:
            home = self.build_home(directory)
            out, err = io.StringIO(), io.StringIO()
            argv = sys.argv
            sys.argv = ['refresh', '--home', str(home), '--no-color']
            try:
                with patch.object(refresh, 'RULES', {'agents': refresh.RULES['agents']}), \
                     patch.object(refresh, 'CANONICAL_MODS', {'agents'}), \
                     patch.object(refresh, 'ASSET_GROUPS', {}), \
                     patch.object(refresh, 'EXTERNAL_MODS', set()), \
                     contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = refresh.main()
            finally:
                sys.argv = argv
            text = out.getvalue()
            self.assertEqual((code, err.getvalue()), (0, ''), text)
            self.assertEqual(text.count('agents -> agents-green'), 1, text)
            self.assertNotIn('File exists', text)
            self.assertTrue((home / 'mods/agents-green/main.js').exists())
            self.assertEqual(sorted(p.name for p in (home / 'mods').glob('.refresh-*')), [], 'staging left behind')


class RefreshExternalBlocked(unittest.TestCase):
    """A refused clone leaves the third-party patches unwritten, and the run says so.

    The patches deliberately ride the clone transaction: a refusal means the home is left
    as it was. What the report must never do is print "patched" for a write it skipped.
    """

    upstream = RefreshGithubPatches.upstream

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        (self.home / 'mods/github').mkdir(parents=True)
        self.github = self.home / 'mods/github/main.js'
        self.github.write_bytes(self.upstream)

    def run_refresh(self, *args):
        out, err = io.StringIO(), io.StringIO()
        argv = sys.argv
        sys.argv = ['refresh', '--home', str(self.home), '--no-color', *args]
        try:
            with patch.object(refresh, 'RULES', {'missing': [('const old = 1;', 'const updated = 1;', 1)]}), \
                 patch.object(refresh, 'CANONICAL_MODS', set()), \
                 patch.object(refresh, 'ASSET_GROUPS', {}), \
                 patch.object(refresh, 'SIZE_MODS', set()), \
                 contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = refresh.main()
        finally:
            sys.argv = argv
        return code, out.getvalue(), err.getvalue()

    def test_a_refused_clone_reports_the_external_patch_as_blocked(self):
        code, out, err = self.run_refresh()
        self.assertEqual((code, err), (1, ''), out)
        self.assertIn('refused', out)
        self.assertIn('blocked (nothing written', out)
        self.assertNotIn('patched', out)
        self.assertNotRegex(out, r'github\s+patched')
        self.assertEqual(self.github.read_bytes(), self.upstream)

    def test_a_dry_run_does_not_call_a_skipped_patch_blocked(self):
        code, out, err = self.run_refresh('--dry-run')
        self.assertEqual((code, err), (1, ''), out)   # the missing clone is still a refusal
        self.assertIn('would patch', out)
        self.assertNotIn('blocked', out)
        self.assertEqual(self.github.read_bytes(), self.upstream)

    def test_only_still_writes_the_patch_because_no_clone_can_fail(self):
        code, out, err = self.run_refresh('--only', 'github')
        self.assertEqual((code, err), (0, ''), out)
        text = self.github.read_bytes().decode('utf-8')
        self.assertIn('remembered("github.repos")', text)
        self.assertIn('if (!cwd) return;', text)
        self.assertNotIn('blocked', out)


class RefreshCreditsFooter(unittest.TestCase):
    """The sidebar footer shows how many NaN credits the plan has this period."""

    root = Path(__file__).resolve().parents[1]

    def shipped(self):
        return (self.root / 'tests/fixtures/herdr-v0.1.16/workspace-chrome.js').read_text(encoding='utf-8')

    def patched(self):
        text, _report, _sizes, _unknown = refresh.patch_base(self.shipped(), 'workspace-chrome')
        return text

    def test_the_footer_draws_the_credits_block_above_settings(self):
        # design/provider-meters, artboard 03 ("Pestanas con medidores"): the tab strip
        # and the active provider's panel ride one condition and sit above Settings.
        text = self.patched()
        self.assertIn('.id("nan-credits")', text, 'the collapsed rail keeps the bar + dot block')
        self.assertIn('Tabs.new("provider-tabs")', text)
        self.assertIn('.id("provider-panel")', text)
        self.assertLess(text.index('creditBlock(t, collapsed)'), text.index('row("settings"'))

    def test_the_tab_strip_has_a_real_tab_per_provider_with_a_reading(self):
        # S2/S5: gpui-base's Tabs/Tab carry the tablist/tab roles and the selected state
        # (a plain role("tab") is not in gpui-kit's Role union); the strip draws one per
        # provider with a reading, in NaN -> Codex -> Claude order, the active one raised.
        text = self.patched()
        self.assertIn('import { h_flex, v_flex, Progress, ProgressTrack, ProgressIndicator, Tabs, Tab } from "gpui-base";', text)
        self.assertIn('Tabs.new("provider-tabs").accessibility_label("Pi providers")', text)
        self.assertIn('.children(ids.map(id => {', text)
        self.assertIn('Tab.new(`provider-tab-${id}`).selected(here)', text)
        self.assertNotIn('.accessibility_selected(', text)
        self.assertNotIn('.role("tab")', text)
        self.assertIn('const ids = ["nan", "codex", "claude"].filter(id => Boolean(readings[id]));', text)
        self.assertIn('.on_click((_e, cx) => { this.activeTab = id; setShared(CREDITS_ACTIVE, id); this.fitFooter(readings, id); cx.notify(); })', text)
        self.assertIn('.when(here, el => el.bg(t.raised).border(1).border_color(t.border).text_color(t.foreground))', text)
        # theme() has no `line` colour: border_color(t.line) passed nil and the whole view
        # failed to re-render ("expected a string, got nil").
        self.assertNotIn('t.line', text)

    def test_the_panel_and_the_footer_follow_the_active_providers_rows(self):
        # The panel is as tall as its rows (8 + 15 + 19 x rows) and the footer block is
        # resized with it (132 + 19 x rows; rail 100; no reading 69), so NaN stays compact
        # like the artboard and Claude's three windows never clip. child() takes one
        # argument: the bars go through children(), or they are silently dropped.
        text = self.patched()
        self.assertIn('const panelPx = 8 + 15 + 19 * Math.max(1, windows.length);', text)
        self.assertIn('.id("provider-panel").w_full().h(panelPx).justify_center().pt(4).px(8).pb(4).gap(4)', text)
        self.assertIn('.children([head, ...bars]);', text)
        self.assertNotIn('.child(head, ...bars)', text)
        self.assertIn('return h_flex().w_full().h(15).items_center().gap(8)', text)
        self.assertIn('const head = h_flex().w_full().h(15).items_center().text_size(11.5)', text)
        self.assertIn('return id === "nan" ? 1 : (r.windows?.length ?? 0);', text)
        self.assertIn('if (!rows) return 69;', text)
        self.assertIn('if (narrow()) return 100;', text)
        self.assertIn('return 132 + 19 * rows;', text)
        self.assertIn('run("layout.resize", { id: "sidebar-footer", px });', text)
        self.assertIn('this.fitFooter(all, activeId(all, this.activeTab));', text)
        self.assertIn('this.activeTab = id; setShared(CREDITS_ACTIVE, id); this.fitFooter(readings, id); cx.notify();', text)

    def test_each_tab_carries_the_real_mark(self):
        # S2/L2: the real marks -- the NaN PNG and the simple-icons paths for OpenAI and
        # Anthropic, single-colour SVGs so svg() masks them to the theme's tint.
        text = self.patched()
        self.assertIn('nan: "mods/workspace-chrome-green/nan.png"', text)
        self.assertIn('codex: "mods/workspace-chrome-green/openai.svg"', text)
        self.assertIn('claude: "mods/workspace-chrome-green/anthropic.svg"', text)
        for name in ('openai.svg', 'anthropic.svg'):
            self.assertIn(name, refresh.PROBE_FILES['workspace-chrome'])
            icon = refresh.embedded_resource(f'mods/workspace-chrome-green/{name}')
            self.assertTrue(icon.startswith(b'<svg'), name)
            self.assertIn(b'<path', icon, f'{name} must carry the real simple-icons path')
            self.assertEqual(icon, (self.root / f'mods/workspace-chrome-green/{name}').read_bytes())

    def test_the_panel_shows_the_active_provider_and_every_window(self):
        # S4: header (title + figures/reset) and one labelled bar per reported window;
        # the panel is the provider's link, without a hover background.
        text = self.patched()
        self.assertIn('const on = activeId(readings, this.activeTab);', text)
        self.assertIn('.child(div().text_color(t.muted).child(readingTitle(r)))', text)
        self.assertIn('.child(div().flex_none().text_size(11.5).text_color(tone).child(figure));', text)
        self.assertIn('.on_click(() => this.openCredits(on)).tooltip(tip)', text)
        self.assertIn('cursor_pointer().role("link")', text)
        # The invisible link: no hover background on the panel.
        self.assertNotIn('hover(s => s.bg(t.hover)).on_click(() => this.openCredits', text)

    def test_the_panel_normalises_each_provider_with_the_shared_helpers(self):
        # S6: both sources go through the same functions the local fetches use.
        text = self.patched()
        self.assertIn('const windows = on === "nan"', text)
        self.assertIn('? [{ label: "", pct: creditPercent(r), resets: null }]', text)
        self.assertIn(': r.windows ?? [];', text)
        self.assertIn('const tone = creditColor(w.pct, t);', text)
        helper = refresh.embedded_resource('mods/workspace-chrome-green/providers.js').decode('utf-8')
        self.assertIn('export function codexFromUsage', helper)
        self.assertIn('export function claudeFromUsage', helper)
        self.assertIn('export function readingsFromAnswers', helper)

    def test_the_rail_keeps_the_bar_and_the_active_providers_dot(self):
        # S7: collapsed, the block is the 32 px bar and a dot of the active provider's
        # colour, and the tooltip is the full reading.
        text = self.patched()
        self.assertIn('if (collapsed) return this.creditRow(t);', text)
        self.assertIn('.child(div().size(8).rounded_full().bg(tone));', text)
        self.assertIn('Progress.new("nan-credits-bar").value(pct).accessibility_label(tip).w(32)', text)

    def test_the_clone_asks_once_a_minute_and_keeps_the_readings_shared(self):
        text = self.patched()
        self.assertIn('cx.timer.every(CREDITS_RETRY, cx => this.refreshCredits(cx));', text)
        self.assertIn('this.nanReadings = shared(CREDITS_KEY) ?? null;', text)
        self.assertIn('this.otherReadings = shared(CREDITS_OTHER) ?? {};', text)
        self.assertIn('setShared(CREDITS_KEY, nan);', text)
        self.assertIn('setShared(CREDITS_OTHER, others);', text)

    def test_the_first_reading_retries_in_seconds_before_settling_to_a_minute(self):
        # A cold start fails the first attempt (the Herdr machine and its SSH are still
        # coming up): due() had already spent the interval, so the meters stayed out for a
        # whole minute. Without a reading the timer asks again every few seconds, bounded.
        text = self.patched()
        self.assertIn('this.tries = 0;', text)
        self.assertIn('creditsWait(Object.keys(this.allReadings()).length > 0, this.tries)', text)
        self.assertIn('this.tries += 1;', text)
        helper = refresh.embedded_resource('mods/workspace-chrome-green/providers.js').decode('utf-8')
        self.assertIn('export function creditsWait', helper)
        self.assertIn('export const CREDITS_RETRY', helper)

    def test_only_the_footer_copy_polls_the_usage_endpoints(self):
        # The brand block and the footer are the same mod mounted twice and share one
        # module: the brand, mounted first, spent due()'s interval and the footer kept
        # the empty cache it read at init, so the meters only came back when a layout
        # change remounted the block.
        text = self.patched()
        self.assertIn('try { live = props() ?? p; } catch { live = p; }', text)
        self.assertIn('if (!footerCopy(live, p)) return;', text)
        self.assertLess(text.index('if (!footerCopy(live, p)) return;'),
                        text.index('this.refreshCredits(cx);'))
        self.assertLess(text.index('if (!footerCopy(live, p)) return;'),
                        text.index('cx.timer.every(CREDITS_RETRY'))
        helper = refresh.embedded_resource('mods/workspace-chrome-green/providers.js').decode('utf-8')
        self.assertIn('export function footerCopy', helper)

    def test_the_clone_reads_pis_own_credentials_and_asks_the_usage_endpoints(self):
        # S3: the providers come from Pi's auth store (both agent folders, api_key and
        # oauth shapes, expired entries and !command keys skipped).
        text = self.patched()
        self.assertIn('import { theme, run, props, window, shared, setShared, updates, layout, home, readTextFile, exec, machines } from "herdr";', text)
        self.assertIn('import { CREDITS_KEY, CREDITS_OTHER, CREDITS_ACTIVE, CREDITS_ROUTE, CREDITS_TICK, CREDITS_RETRY, creditsWait, due, footerCopy, localProviders, fetchProviders, remoteCredits, creditColor, creditPercent, creditPercentText, readingTitle, readingTooltip, panelNum, activeId, sameCredits, sameReading, creditsUrl, openUrlArgv } from "./providers.js";', text)
        self.assertIn('localProviders(async path => readTextFile(path), home())', text)
        self.assertIn('let next = await fetchProviders(fetch, providers);', text)
        helper = refresh.embedded_resource('mods/workspace-chrome-green/providers.js').decode('utf-8')
        self.assertIn('https://api.nan.builders/v1/usage?start_date=', helper)
        self.assertIn('.gentle-shell/agent', helper)
        self.assertIn('export function providersFromStore', helper)
        self.assertIn('entry.type !== "oauth"', helper)
        self.assertIn('entry.expires <= now', helper)
        self.assertIn('startsWith("!")', helper)

    def test_the_clone_asks_the_machine_where_pi_lives_through_herdr_core(self):
        # Pi runs in a Herdr machine (Add machine, over SSH) while the window lives on
        # Windows: the probe runs there through exec's `on` and only the figures return.
        text = self.patched()
        self.assertIn('const found = await remoteCredits(exec, machines().map(m => m.name), route);', text)
        self.assertIn('next = found.readings;', text)
        self.assertIn('setShared(CREDITS_ROUTE, { machine: found.machine, python: found.python });', text)
        helper = refresh.embedded_resource('mods/workspace-chrome-green/providers.js').decode('utf-8')
        self.assertIn('await run(python, ["-c", REMOTE_PROBE], { on: machine, timeout: 20000 })', helper)
        self.assertNotIn('wsl.exe', helper)
        # T2/S6: the probe answers for every provider at once, still GETs only.
        self.assertIn('CODEX_USAGE_URL', helper)
        self.assertIn('CLAUDE_USAGE_URL', helper)
        self.assertNotIn('grant_type', helper, 'no token refresh: only GETs go out')
        self.assertNotIn('oauth/token', helper)

    def test_the_clone_installs_the_credits_helper_it_imports(self):
        self.assertIn('providers.js', refresh.PROBE_FILES['workspace-chrome'])
        helper = refresh.embedded_resource('mods/workspace-chrome-green/providers.js')
        self.assertEqual(helper.replace(b'\r\n', b'\n'),
                         (self.root / 'mods/workspace-chrome-green/providers.js').read_bytes().replace(b'\r\n', b'\n'))

    def test_the_clone_installs_the_nan_favicon(self):
        # The 180 px apple-touch-icon scaled to 40x40 (shown at 20 px, crisp at 2x), RGBA
        # with the background square transparent; byte for byte the repo copy and the
        # embedded one. Colour type 6 is the guard: an opaque square looks like a plate.
        import struct

        self.assertIn('nan.png', refresh.PROBE_FILES['workspace-chrome'])
        icon = refresh.embedded_resource('mods/workspace-chrome-green/nan.png')
        self.assertEqual(icon[:8], b'\x89PNG\r\n\x1a\n')
        self.assertEqual(struct.unpack('>II', icon[16:24]), (40, 40))
        self.assertEqual(icon[25], 6, 'nan.png must be RGBA with a transparent background')
        self.assertEqual(icon, (self.root / 'mods/workspace-chrome-green/nan.png').read_bytes())
        self.assertEqual(refresh.PROBE_FILES['workspace-chrome']['nan.png'],
                         'mods/workspace-chrome-green/nan.png')

    def test_the_reference_clone_is_what_the_script_generates(self):
        reference = (self.root / 'mods/workspace-chrome-green/main.js').read_text(encoding='utf-8')
        self.assertEqual(self.patched(), reference.replace('\r\n', '\n'))

    def test_a_hairline_separates_the_credits_from_settings(self):
        # design/credits-footer part 4f5584eb6b78 ("Separa este bloque de Settings"):
        # the divider rides the credits row's own condition, so both vanish together.
        text = self.patched()
        self.assertIn('creditDivider(t) {', text)
        self.assertIn('return h_flex().w_full().pt(6).pb(4).child(div().w_full().h(1).flex_none().bg(t.border));', text)
        # The line spans the footer's inner width; the credits block keeps its px 8, so
        # its bar stays narrower than the divider, as in the artboard.
        self.assertNotIn('px(8).pt(6).pb(4)', text)
        self.assertLess(text.index('this.creditBlock(t, collapsed)).child(this.creditDivider(t))'), text.index('row("settings"'))

    def test_the_credits_block_links_to_each_providers_page(self):
        # S4: NaN opens its dashboard, Codex and Claude their own usage pages.
        text = self.patched()
        self.assertIn('.cursor_pointer().role("link")', text)
        self.assertIn('.on_click(() => this.openCredits(on)).tooltip(tip)', text)
        # The link is invisible: no hover background, the block keeps its look.
        self.assertNotIn('hover(s => s.bg(t.hover)).on_click(() => this.openCredits', text)
        self.assertIn('const { command, args } = openUrlArgv(creditsUrl(id), window()?.platform);', text)
        self.assertIn('exec(command, args).catch(() => {});', text)
        helper = refresh.embedded_resource('mods/workspace-chrome-green/providers.js').decode('utf-8')
        self.assertIn('https://cloud.nan.builders/dashboard', helper)
        self.assertIn('https://chatgpt.com/codex/settings/usage', helper)
        self.assertIn('https://claude.ai/settings/usage', helper)

    def test_the_bar_and_its_percentage_share_one_line(self):
        # design part 6218991e59e3: [bar ----] [40%] on the same row; the bar takes the
        # rest of the width (flex_1) and the figure stays at its end. The NaN panel's
        # single bar row shares it, and the spent NaN reading still runs the ramp to red.
        text = self.patched()
        self.assertIn('return h_flex().w_full().h(15).items_center().gap(8)', text)
        self.assertIn('.child(Progress.new(`provider-bar-${w.label || on}`).value(w.pct).accessibility_label(tip).flex_1()', text)
        self.assertIn('.child(div().flex_none().text_size(11.5).text_color(tone).child(figure));', text)
        # design comment jva571fb: the bar and its figure run green -> yellow -> orange ->
        # red with the percentage; a frozen account is red whatever the figure says.
        self.assertIn('const tone = creditColor(w.pct, t);', text)
        self.assertIn('const spent = r.kind === "nan" && (r.frozen || r.remaining <= 0);', text)
        self.assertIn('const tone = creditColor(spent ? 100 : pct, t);', text)
        helper = refresh.embedded_resource('mods/workspace-chrome-green/providers.js').decode('utf-8')
        self.assertIn('#FF8A00', helper)
        self.assertIn('.id("nan-credits").w_full().items_center().pt(4)', text)

    def test_the_bundled_layout_gives_the_footer_room_for_the_providers_block(self):
        # Worst case (Claude with Opus, fixed panel): 4 pt + 30 tabs (6 pt + 24)
        # + 80 panel + 11 divider (6 above the hairline, 1 line, 4 below)
        # + 28 Settings + 28 Add machine + 8 pb = 189 px.
        import json

        data = json.loads(refresh.embedded_resource('layouts/my-green.json').decode('utf-8'))
        found = {}

        def walk(node):
            if not isinstance(node, dict):
                return
            if node.get('id') == 'sidebar-footer':
                found['px'] = (node.get('size') or {}).get('px')
            for child in node.get('children') or []:
                walk(child)

        walk(data)
        self.assertEqual(found.get('px'), 189)

    def test_the_patched_clone_still_parses(self):
        ok, how = refresh.syntax_ok(self.patched())
        self.assertTrue(ok, how)

    def test_a_clone_from_before_the_rename_refreshes_and_drops_the_old_helper(self):
        # nan-credits.js was the helper's name before it covered three providers; a clone
        # installed by the old script must refresh (not refuse on the strays) and forget it.
        import subprocess

        root = self.root
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            stock = home / 'mods/workspace-chrome'
            stock.mkdir(parents=True)
            for name in ('main.js', 'mod.json'):
                (stock / name).write_bytes((root / 'mods/workspace-chrome' / name).read_bytes()
                                           if (root / 'mods/workspace-chrome' / name).exists()
                                           else b'{"place":"none"}\n' if name == 'mod.json'
                                           else (root / 'tests/fixtures/herdr-v0.1.16/workspace-chrome.js').read_bytes())
            run = lambda: subprocess.run([sys.executable, '-B', str(root / 'refresh-mod-clones.py'),
                                          '--home', str(home), '--only', 'workspace-chrome', '--no-color'],
                                         capture_output=True, text=True)
            first = run()
            self.assertEqual((first.returncode, first.stderr), (0, ''), first.stdout)
            clone = home / 'mods/workspace-chrome-green'
            self.assertTrue((clone / 'providers.js').exists())
            (clone / 'nan-credits.js').write_bytes(b'// stale helper from before the rename\n')
            second = run()
            self.assertEqual((second.returncode, second.stderr), (0, ''), second.stdout)
            self.assertIn('refreshed', second.stdout)
            self.assertFalse((clone / 'nan-credits.js').exists(), 'the retired helper goes away')
            self.assertTrue((clone / 'providers.js').exists())
