#!/usr/bin/env python3
"""Take a freshly opened Herdr App home to the neon-green setup in one command.

What this adds over `refresh-mod-clones.py`: that installer is deliberately offline
and single-file, so it never fetches the third-party mods, never copies the Matrix
background, and never touches the person's `keys.json`. Those are the steps a new
machine still needs by hand. This script does only those, then hands over to the
installer for everything else — the themes, the layout, the settings, the editor and
preview mods and the clones all still come from the installer's own bundle, so there is
one source of truth for them.

    python3 setup-herdr-app.py --home "/mnt/c/Users/<USER>/.config/herdr-app"

    python3 setup-herdr-app.py --home PATH --dry-run    # report only, write nothing
    python3 setup-herdr-app.py --home PATH --force      # re-download the third-party
                                                       # mods and the background over
                                                       # local edits (previous copies
                                                       # move into mod-backups/)

The home must already exist and Herdr must have been opened once: the app writes its
own base mods, and the clones come from those. A home without `mods/agents/main.js`
stops the script before it writes anything.

The four third-party mods are copied only when the folder is missing. Once
`refresh-mod-clones.py` has patched them they no longer match upstream, so an existing
folder is left alone unless --force is given. Because of that, a run that has nothing
to copy does not clone anything: no network, no writes.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

VERSION = "1.0"

# Upstream repos and the folders worth taking from each: (repo dir inside the clone,
# destination name inside <home>/mods/). Order is the order they are reported in.
UPSTREAMS = (
    ("herdr-mods", "https://github.com/munza/herdr-mods",
     (("better-files/mods/better-files", "better-files"),
      ("better-changes/mods/better-changes", "better-changes"))),
    ("herdr-github", "https://github.com/alarboulletmarin/herdr-github",
     (("mods/github", "github"),
      ("mods/git", "git"))),
)

BACKGROUND = Path("backgrounds/matrix-rain.png")
# The one section of keys.json this project owns. Every other key in that file is the
# person's and is copied through untouched.
KEYS_SECTION = "mod:editor-green"
KEYS_BINDINGS = {
    "ctrl-s": "editor-green.save",
    "ctrl-r": "editor-green.reload",
    "cmd-s": "editor-green.save",
    "cmd-r": "editor-green.reload",
}
BACKUP_DIR = "mod-backups"
INSTALLER = "refresh-mod-clones.py"
COLOR = False


class Refused(Exception):
    """A step that must not be forced: the home is wrong or a file is not ours to rewrite."""


def bold(text: str) -> str:
    return f"\x1b[1m{text}\x1b[0m" if COLOR else text


def dim(text: str) -> str:
    return f"\x1b[2m{text}\x1b[0m" if COLOR else text


def red(text: str) -> str:
    return f"\x1b[31m{text}\x1b[0m" if COLOR else text


def yellow(text: str) -> str:
    return f"\x1b[33m{text}\x1b[0m" if COLOR else text


def green(text: str) -> str:
    return f"\x1b[32m{text}\x1b[0m" if COLOR else text


def field(name: str, value: str, width: int = 7) -> str:
    return f"  {dim(name.ljust(width))} {value}"


def backup_path(backups: Path, name: str) -> Path:
    """A backup name that does not collide with the ones this script already wrote."""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    candidate = backups / f"{name}.bak-{stamp}"
    counter = 1
    while candidate.exists() or candidate.is_symlink():
        counter += 1
        candidate = backups / f"{name}.bak-{stamp}-{counter}"
    return candidate


def fetch(url: str, destination: Path) -> None:
    """Shallow-clone one upstream. The only network call in the script, and the seam tests patch."""
    git = shutil.which("git")
    if git is None:
        raise Refused("git not found on PATH; the third-party mods are cloned from their upstreams")
    completed = subprocess.run([git, "clone", "--depth", "1", "--quiet", url, str(destination)],
                               capture_output=True, text=True)
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip().splitlines()
        raise Refused(f"could not clone {url}: {detail[-1] if detail else completed.returncode}")


def plan_mod(home: Path, name: str, *, force: bool) -> dict:
    """One third-party mod folder. Only ever written when missing, or with --force."""
    target = home / "mods" / name
    if target.is_symlink():
        raise Refused(f"{target} is a link; not deciding what it points at")
    if target.exists():
        if not force:
            return {"mod": name, "kind": "present",
                    "state": "already there (left alone; patched in place by the installer)",
                    "target": target}
        return {"mod": name, "kind": "replace", "state": "refreshed from upstream", "target": target}
    return {"mod": name, "kind": "new", "state": "created", "target": target}


def plan_background(home: Path, *, force: bool) -> dict:
    """The bundled background follows the installer's asset rules: create, match, or refuse."""
    source = Path(__file__).resolve().parent / BACKGROUND
    target = home / BACKGROUND
    if not source.is_file():
        raise Refused(f"{source} is missing; this script must run from a complete checkout")
    if target.is_symlink():
        raise Refused(f"{target} is a link; not deciding what it points at")
    if not target.exists():
        return {"asset": str(BACKGROUND), "kind": "new", "state": "created", "source": source, "target": target}
    if target.read_bytes() == source.read_bytes():
        return {"asset": str(BACKGROUND), "kind": "same", "state": "already matches (nothing written)"}
    if not force:
        raise Refused(f"{target} differs from the checkout; --force replaces it (the previous "
                      "copy moves into mod-backups/ first)")
    return {"asset": str(BACKGROUND), "kind": "replace", "state": "replaced", "source": source, "target": target}


def settings_notice(home: Path, *, force: bool) -> str | None:
    """Herdr writes its own settings.json on first launch, so a new machine always has one.

    `refresh-mod-clones.py` will not replace a file that differs without --force, which makes
    that refusal unavoidable rather than rare: say so before the person reads it as an error.
    """
    if force:
        return None
    bundled = Path(__file__).resolve().parent / "settings.json"
    target = home / "settings.json"
    if not bundled.is_file() or not target.is_file() or target.is_symlink():
        return None
    try:
        if target.read_bytes() == bundled.read_bytes():
            return None
    except OSError:
        return None
    return ("settings.json differs from the bundled copy (Herdr wrote its own on first launch); "
            f"{INSTALLER} refuses it without --force \u2014 re-run with --force to adopt the neon "
            "settings, the previous copy goes to mod-backups/")


def plan_keys(home: Path) -> dict:
    """Create keys.json, or merge the one section this project owns into the person's file."""
    target = home / "keys.json"
    if target.is_symlink():
        raise Refused(f"{target} is a link; not deciding what it points at")
    if not target.exists():
        return {"asset": "keys.json", "kind": "new", "state": "created",
                "payload": {KEYS_SECTION: dict(KEYS_BINDINGS)}, "target": target}
    try:
        current = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise Refused(f"{target} could not be read as JSON ({exc}); add this section by hand: "
                      f"{json.dumps({KEYS_SECTION: KEYS_BINDINGS})}") from exc
    if not isinstance(current, dict):
        raise Refused(f"{target} is not a JSON object; add this section by hand: "
                      f"{json.dumps({KEYS_SECTION: KEYS_BINDINGS})}")
    if current.get(KEYS_SECTION) == KEYS_BINDINGS:
        return {"asset": "keys.json", "kind": "same", "state": "already matches (nothing written)",
                "target": target}
    merged = {**current, KEYS_SECTION: dict(KEYS_BINDINGS)}
    state = "section added" if KEYS_SECTION not in current else "section updated"
    return {"asset": "keys.json", "kind": "merge", "state": state, "payload": merged, "target": target}


def write_backup(home: Path, target: Path, *, dry_run: bool) -> None:
    if dry_run:
        return
    backups = home / BACKUP_DIR
    backups.mkdir(exist_ok=True)
    saved = backup_path(backups, target.name)
    if target.is_dir() and not target.is_symlink():
        shutil.copytree(target, saved, symlinks=True)
    else:
        shutil.copy2(target, saved)


def apply_mod(home: Path, plan: dict, source: Path, *, dry_run: bool, backup: bool) -> None:
    if dry_run or plan["kind"] == "present":
        return
    target: Path = plan["target"]
    if plan["kind"] == "replace":
        if backup:
            write_backup(home, target, dry_run=dry_run)
        shutil.rmtree(target)
    shutil.copytree(source, target, symlinks=True)


def apply_asset(home: Path, plan: dict, *, dry_run: bool) -> None:
    if dry_run or plan["kind"] == "same":
        return
    target: Path = plan["target"]
    # A replaced file and a merged one both keep the previous copy: keys.json is the
    # person's file and the only honest way to touch it is leaving what it said before.
    if plan["kind"] in ("replace", "merge"):
        write_backup(home, target, dry_run=dry_run)
    if "payload" in plan:
        target.write_text(json.dumps(plan["payload"], indent=2) + "\n", encoding="utf-8")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(plan["source"], target)


def run_installer(home: Path, *, dry_run: bool, force: bool) -> int:
    """Hand everything else to the offline installer and keep its exit code."""
    installer = Path(__file__).resolve().parent / INSTALLER
    if not installer.is_file():
        raise Refused(f"{installer} is missing; this script must run from a complete checkout")
    argv = [sys.executable, str(installer), "--home", str(home)]
    if force:
        argv.append("--force")
    if not COLOR:
        argv.append("--no-color")
    if dry_run:
        argv.append("--dry-run")
        print(field("would run", " ".join([INSTALLER, *argv[2:]])))
        return 0
    print()
    return subprocess.run(argv).returncode


def main() -> int:
    home_default = os.environ.get("HERDR_APP_HOME") or str(Path.home() / ".config" / "herdr-app")
    parser = argparse.ArgumentParser(
        description="Install the third-party Herdr mods, the Matrix background and the editor "
                    "shortcuts into a Herdr App home, then run refresh-mod-clones.py for the "
                    "themes, the layout, the settings, the editor and preview mods and the clones.")
    parser.add_argument("--home", default=home_default, help=f"Herdr app home (default: {home_default})")
    parser.add_argument("--dry-run", action="store_true", help="report what would change, write nothing")
    parser.add_argument("--force", action="store_true",
                        help="re-download the third-party mods and the background over local edits "
                             "(their previous copy moves into mod-backups/ first)")
    parser.add_argument("--no-color", action="store_true", help="plain text (also honours NO_COLOR and pipes)")
    args = parser.parse_args()

    global COLOR
    COLOR = not args.no_color and not os.environ.get("NO_COLOR") and sys.stdout.isatty()

    home = Path(args.home).expanduser()
    print(f"{bold('herdr neon-green bootstrap')} {dim('v' + VERSION)}")
    print(field("home", str(home)))
    print(field("script", f"{len([m for _repo, _url, mods in UPSTREAMS for m in mods])} third-party mods "
                          f"\u00b7 {BACKGROUND} \u00b7 keys.json \u00b7 {INSTALLER}"))
    if args.dry_run:
        print(field("mode", yellow("dry run \u2014 nothing will be written")))
    print()

    try:
        if not (home / "mods").is_dir():
            raise Refused(f"{home / 'mods'} not found. Pass --home with the Herdr app home.")
        if not (home / "mods" / "agents" / "main.js").is_file():
            raise Refused(f"{home / 'mods' / 'agents' / 'main.js'} not found. Open Herdr once so it "
                          "creates its base mods, then run this again.")
        mod_plans = [plan_mod(home, name, force=args.force)
                     for _repo, _url, mods in UPSTREAMS for _source, name in mods]
        background = plan_background(home, force=args.force)
        keys = plan_keys(home)
        notice = settings_notice(home, force=args.force)
    except Refused as exc:
        print(f"{red('error')} {exc}", file=sys.stderr)
        return 2

    wanted = args.force or any(plan["kind"] != "present" for plan in mod_plans)
    sources: dict[str, Path] = {}
    try:
        if wanted and not args.dry_run:
            with tempfile.TemporaryDirectory(prefix="herdr-bootstrap-") as temporary:
                for repo, url, mods in UPSTREAMS:
                    destination = Path(temporary) / repo
                    print(f"  {dim('clone')} {url}")
                    fetch(url, destination)
                    for source, name in mods:
                        if not (destination / source).is_dir():
                            raise Refused(f"{url} has no {source}/; upstream moved its layout")
                        sources[name] = destination / source
                print()
                for plan in mod_plans:
                    apply_mod(home, plan, sources.get(plan["mod"], Path()), dry_run=args.dry_run,
                              backup=not args.dry_run)
        apply_asset(home, background, dry_run=args.dry_run)
        apply_asset(home, keys, dry_run=args.dry_run)
    except Refused as exc:
        print(f"{red('error')} {exc}", file=sys.stderr)
        return 2

    for plan in mod_plans:
        print(f"  {plan['mod']}")
        print(f"    state {plan['state']}")
    for plan in (background, keys):
        print(f"  {plan['asset']}")
        print(f"    state {plan['state']}")

    if notice:
        print()
        print(f"  {yellow('note')} {notice}")

    print()
    print(f"  {dim('below')} the bundled assets, the clones and the third-party patches, from {INSTALLER}")
    return run_installer(home, dry_run=args.dry_run, force=args.force)


if __name__ == "__main__":
    sys.exit(main())
