import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
loader = importlib.util.spec_from_file_location('bootstrap', root / 'setup-herdr-app.py')
bootstrap = importlib.util.module_from_spec(loader)
sys.modules[loader.name] = bootstrap
loader.loader.exec_module(bootstrap)


class Bootstrap(unittest.TestCase):
    """The one-command install: third-party mods, background, keys.json, then the installer."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name) / 'home'
        self.put('mods/agents/main.js', b'// base mod\n')
        self.calls = {'fetch': [], 'installer': []}

    def put(self, relative, data):
        file = self.home / relative
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        return file

    def snapshot(self):
        return {str(p.relative_to(self.home)): p.read_bytes() if p.is_file() else None
                for p in self.home.rglob('*')}

    def fake_fetch(self, url, destination):
        """Stand in for `git clone`: lay out the two upstream trees the way they ship."""
        self.calls['fetch'].append(url)
        files = {
            'herdr-mods': ('better-files/mods/better-files/main.js', 'better-changes/mods/better-changes/main.js'),
            'herdr-github': ('mods/github/main.js', 'mods/git/main.js'),
        }
        repo = next(name for name in files if name in url)
        for relative in files[repo]:
            target = Path(destination) / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b'// upstream\n')

    def fake_installer(self, home, *, dry_run, force):
        self.calls['installer'].append({'home': home, 'dry_run': dry_run, 'force': force})
        return 0

    def call(self, *args, fetch=None, installer=None):
        out, err = io.StringIO(), io.StringIO()
        argv = sys.argv
        sys.argv = ['setup-herdr-app.py', '--home', str(self.home), '--no-color', *args]
        try:
            with patch.object(bootstrap, 'fetch', fetch or self.fake_fetch), \
                 patch.object(bootstrap, 'run_installer', installer or self.fake_installer), \
                 contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = bootstrap.main()
        finally:
            sys.argv = argv
        return code, out.getvalue(), err.getvalue()

    # -- the home has to be the one Herdr already opened ------------------------------

    def test_a_home_without_the_base_mods_stops_before_writing(self):
        (self.home / 'mods/agents/main.js').unlink()
        before = self.snapshot()
        code, out, err = self.call()
        self.assertEqual(code, 2)
        self.assertIn('mods/agents/main.js', err)
        self.assertIn('Open Herdr once', err)
        self.assertEqual(self.calls, {'fetch': [], 'installer': []})
        self.assertEqual(self.snapshot(), before)

    def test_a_missing_mods_directory_names_the_home(self):
        empty = Path(tempfile.mkdtemp())
        self.home = empty
        code, _out, err = self.call()
        self.assertEqual(code, 2)
        self.assertIn(str(empty / 'mods'), err)

    # -- dry run ---------------------------------------------------------------------

    def test_a_dry_run_reports_without_cloning_or_writing(self):
        before = self.snapshot()
        code, out, err = self.call('--dry-run')
        self.assertEqual((code, err), (0, ''), out)
        self.assertEqual(self.calls['fetch'], [])
        self.assertEqual(self.calls['installer'], [{'home': self.home, 'dry_run': True, 'force': False}])
        self.assertIn('dry run', out)
        self.assertEqual(self.snapshot(), before)

    # -- a full run ------------------------------------------------------------------

    def test_a_full_run_copies_the_four_mods_the_background_and_the_keys(self):
        code, out, err = self.call()
        self.assertEqual((code, err), (0, ''), out)
        for name in ('better-files', 'better-changes', 'github', 'git'):
            self.assertTrue((self.home / 'mods' / name / 'main.js').is_file(), name)
        self.assertEqual((self.home / 'backgrounds/matrix-rain.png').read_bytes(),
                         (root / 'backgrounds/matrix-rain.png').read_bytes())
        self.assertEqual(json.loads((self.home / 'keys.json').read_text()),
                         {'mod:editor-green': bootstrap.KEYS_BINDINGS})
        self.assertEqual(self.calls['installer'],
                         [{'home': self.home, 'dry_run': False, 'force': False}])
        self.assertEqual(len(self.calls['fetch']), 2)

    def test_the_installer_exit_code_is_the_scripts_exit_code(self):
        code, _out, _err = self.call(installer=lambda *a, **k: 3)
        self.assertEqual(code, 3)

    # -- idempotence -----------------------------------------------------------------

    def test_a_second_run_writes_nothing_and_does_not_clone(self):
        self.assertEqual(self.call()[0], 0)
        before = self.snapshot()
        self.calls['fetch'].clear()
        code, out, err = self.call()
        self.assertEqual((code, err), (0, ''), out)
        self.assertEqual(self.calls['fetch'], [])
        self.assertEqual(len(self.calls['installer']), 2)
        self.assertEqual(self.snapshot(), before)
        self.assertNotIn('created', out)

    def test_an_existing_mod_folder_is_left_alone_unless_forced(self):
        local = self.put('mods/github/main.js', b'// patched by the installer\n')
        self.assertEqual(self.call()[0], 0)
        self.assertEqual(local.read_bytes(), b'// patched by the installer\n')
        self.assertTrue((self.home / 'mods/git/main.js').is_file())

        self.assertEqual(self.call('--force')[0], 0)
        self.assertEqual(local.read_bytes(), b'// upstream\n')
        # --force replaces all four, so every one of them keeps its previous copy.
        github = [p for p in (self.home / 'mod-backups').iterdir() if p.name.startswith('github.bak-')]
        self.assertEqual(len(github), 1)
        self.assertEqual((github[0] / 'main.js').read_bytes(), b'// patched by the installer\n')

    # -- keys.json -------------------------------------------------------------------

    def test_an_existing_keys_file_keeps_the_persons_keys(self):
        keys = self.put('keys.json', json.dumps({'cmd-p': 'workbench.palette', 'mod:x': {'a': 'b'}}).encode())
        self.assertEqual(self.call()[0], 0)
        merged = json.loads(keys.read_text())
        self.assertEqual(merged['cmd-p'], 'workbench.palette')
        self.assertEqual(merged['mod:x'], {'a': 'b'})
        self.assertEqual(merged['mod:editor-green'], bootstrap.KEYS_BINDINGS)
        backups = sorted(p.name for p in (self.home / 'mod-backups').iterdir())
        self.assertEqual(len(backups), 1)
        self.assertTrue(backups[0].startswith('keys.json.bak-'))
        # the previous content is the one kept, never the merged file
        self.assertEqual(json.loads((self.home / 'mod-backups' / backups[0]).read_text())['cmd-p'],
                         'workbench.palette')

    def test_a_second_run_leaves_an_identical_keys_file_untouched(self):
        self.assertEqual(self.call()[0], 0)
        keys = self.home / 'keys.json'
        before = keys.read_bytes()
        self.assertEqual(self.call()[0], 0)
        self.assertEqual(keys.read_bytes(), before)
        backups = self.home / 'mod-backups'
        self.assertEqual(sorted(backups.iterdir()) if backups.exists() else [], [])

    def test_a_keys_file_that_is_not_json_is_refused_and_left_alone(self):
        keys = self.put('keys.json', b'{ "this": is not json ')
        code, _out, err = self.call()
        self.assertEqual(code, 2)
        self.assertIn('keys.json', err)
        self.assertIn('mod:editor-green', err)
        self.assertEqual(keys.read_bytes(), b'{ "this": is not json ')
        self.assertEqual(self.calls['installer'], [])

    # -- the background --------------------------------------------------------------

    def test_a_differing_background_is_refused_without_force_and_replaced_with_it(self):
        target = self.put('backgrounds/matrix-rain.png', b'not the shipped one')
        code, _out, err = self.call()
        self.assertEqual(code, 2)
        self.assertIn('--force', err)
        self.assertEqual(target.read_bytes(), b'not the shipped one')
        self.assertEqual(self.calls['installer'], [])

        self.assertEqual(self.call('--force')[0], 0)
        self.assertEqual(target.read_bytes(), (root / 'backgrounds/matrix-rain.png').read_bytes())
        self.assertTrue(any(p.name.startswith('matrix-rain.png.bak-')
                            for p in (self.home / 'mod-backups').iterdir()))

    # -- upstream drift --------------------------------------------------------------

    def test_a_missing_upstream_folder_is_refused(self):
        def empty_fetch(url, destination):
            self.calls['fetch'].append(url)
            Path(destination).mkdir(parents=True, exist_ok=True)

        code, _out, err = self.call(fetch=empty_fetch)
        self.assertEqual(code, 2)
        self.assertIn('upstream moved its layout', err)
        self.assertFalse((self.home / 'mods/better-files').exists())
        self.assertEqual(self.calls['installer'], [])

    # -- the settings.json conflict every new machine hits --------------------------

    def test_a_differing_settings_file_is_announced_before_the_installer_refuses_it(self):
        # Herdr writes its own settings.json on first launch, so the refusal is not rare:
        # the plan says so up front instead of leaving it looking like a failure.
        self.put('settings.json', b'{"theme":"herdr-default"}\n')
        code, out, err = self.call()
        self.assertEqual((code, err), (0, ''), out)
        self.assertIn('note', out)
        self.assertIn('settings.json differs from the bundled copy', out)
        self.assertIn('--force', out)

    def test_force_silences_the_settings_note_because_it_replaces_the_file(self):
        self.put('settings.json', b'{"theme":"herdr-default"}\n')
        code, out, err = self.call('--force')
        self.assertEqual((code, err), (0, ''), out)
        self.assertNotIn('settings.json differs', out)

    def test_an_identical_or_absent_settings_file_gets_no_note(self):
        code, out, err = self.call()
        self.assertEqual((code, err), (0, ''), out)
        self.assertNotIn('settings.json differs', out)
        self.put('settings.json', (root / 'settings.json').read_bytes())
        code, out, _err = self.call()
        self.assertEqual(code, 0, out)
        self.assertNotIn('settings.json differs', out)
