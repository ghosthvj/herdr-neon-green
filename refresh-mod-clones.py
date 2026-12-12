#!/usr/bin/env python3
"""Refresh the cloned Herdr mods that put the sidebar on `--surface`.

Herdr replaces `mods/agents`, `mods/spaces` and `mods/workspace-chrome` on every
start and on every app update. The `-green` clones are user files and survive, but
they stop tracking upstream. This script re-copies each clone from the current
shipped mod and re-applies the small, documented patch. It also installs the
personalization's own assets (`layouts/my-green.json`, the two
`themes/verde-neon-*.json`, `settings.json` and the editor and preview mods under
`mods/editor-green/` and `mods/preview-green/`) on a clean Herdr home, without
overwriting hand-edited ones: only `--force` replaces a differing file, moving
the previous copy into `<home>/mod-backups/` first.

The GitHub panel and the `better-files` file tree are different: both are downloaded
from their own repos and must stay where they sit (the layout binds `mod: "github"`
and `mod: "better-files"`; neither gets a `-green` clone). A plain run -- or
`--only` `github` / `better-files` -- re-applies the local fixes to their files
in place. On `mods/github/main.js`: upstream PR #6 for `follow()` (not merged) and
the `github.`-prefixed localStorage keys. On `mods/better-files`: the **Edit** and
**Ver** actions -- the buttons on the preview's action bar (`views/viewer.js`) and
the row's right-click menu entries (`views/context-menu.js`) -- which open the file
in our `editor-green` / `preview-green` mods with `tab.new` on the machine the file
lives on, while the read-only preview on click stays exactly as it is. Each patch is applied, reported
as already there, or -- when the file no longer matches either shape -- left alone
with a warning, never a failed run. A missing mod is an optional mod, reported as
not installed; a file the installed mod does not ship is a warning for that file,
and its siblings are still patched.

    python refresh-mod-clones.py                 # use $HERDR_APP_HOME or ~/.config/herdr-app
    python refresh-mod-clones.py --home PATH     # explicit home
    python refresh-mod-clones.py --dry-run       # report only, write nothing
    python refresh-mod-clones.py --only layout   # one asset group
                                                 # (layout, themes, settings, editor,
                                                 #  preview; repeatable)

Exit codes: 0 all requested work done, 1 something was refused, 2 bad usage.

Safety rules:
  * A mod is only written when every rule matched exactly the expected number of
    times. An upstream refactor makes the script refuse instead of producing a
    clone that silently does nothing.
  * Bundled assets are never overwritten by default: a file in place and different
    from the copy the script carries is reported and left alone; `--force` replaces
    it. That is deliberate: these are files the user edits by hand.
  * The old clone is kept in `<home>/mod-backups/`, never inside `mods/`: a folder
    with `main.js` and `mod.json` there is a mod Herdr would list. The three most
    recent backups per clone and per asset are kept and older ones are pruned.
  * Line endings are preserved (the shipped mods are CRLF); the file is read and
    written as raw text, never re-encoded.
  * `installed.json` and the shipped mods are never touched; a bundled asset is
    only written when it is missing or replaced through `--force`."""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zlib
from stat import S_IMODE, S_ISDIR, S_ISREG
from pathlib import Path
from typing import NamedTuple

# --- what gets patched ------------------------------------------------------
# `theme().chrome` is a colour Herdr derives and no theme file can set; the
# clones ask for `theme().surface` instead, which comes from `colors.surface`.
# `theme().selected` is a derived neutral grey (#1A1C1D) that is in no palette,
# so selected rows use `theme().raised` (the `--panel` token).
#
# (search, replace, expected occurrences in the shipped mod)
# The space card, from design/spaces-panel/02-tarjetas-de-proyecto.html: a colour chip, a
# second line for branch/behind, a third for the agent in it. Inserted as a whole method so the
# rule that adds it stays one line of `find`; upstream's `row()` is left alone (dead) because a
# 75-line find string would break on every Herdr update and take the whole mod down with it.
SPACES_ANCHOR = "  // The rows, under a header per machine once one isn't this computer."
SPACES_CARD = r"""  // A space as a card: its colour, where it stands in git, and who works in it.
  // Its state lives on the left edge, like the agents panel's cards.
  card({ w, i, g, tree }, t) {
    const on = w.active;
    const fromIndex = this.pressed === null ? -1 : spaces().findIndex(s => s.id === this.pressed);
    const colors = shared("space.colors") ?? {};
    const color = colors[w.id] ?? "ansi6";
    const fill = color.startsWith("#") ? color : (MARK[color] ?? t[color]);
    // Done counts: it means the agent finished while you were not looking.
    const edge = w.status === "blocked" ? t.blocked : w.status === "working" ? t.working : w.status === "done" ? t.done : null;
    const ORDER = ["blocked", "working", "done", "idle"];
    const agent = agents().filter(a => a.space === w.id).sort((a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status))[0];
    const who = agent ? (agent.app ?? agent.program?.name ?? "agent") + " \u00b7 " + agent.status : "";
    // The program's own glyph, and the rose for gentle-shell, as the agents panel does it.
    const GENTLE = /gentle[- ]?shell/i;
    const glyphOf = (a) => {
      if (GENTLE.test([a?.app, a?.program?.name].filter(Boolean).join(" ")))
        return svg("mods/agents-green/gentle-shell.svg").size(16).flex_none().text_color(t.muted);
      if (!a?.program?.icon) return null;
      return a.program.tint ? svg(a.program.icon).size(16).flex_none().text_color(t.dim) : image(a.program.icon).w(16).h(16).flex_none();
    };
    const raw = g?.branch ?? "";
    const same = (x) => x.toLowerCase() === w.name.toLowerCase();
    // The branch always shows: a card says where it stands, not only where it is unusual.
    const repo = tree || !g || same(g.name) ? "" : g.name;
    const tail = [repo, raw].filter(Boolean).join(" \u00b7 ");
    return v_flex()
      .relative()
      .id(`space-${w.id}`)
      .mb(6)
      .px(9).pl(11).py(8)
      .flex_none()
      .rounded(8)
      .border_1().border_color(on ? t.hover : t.border)
      .when(on, (el) => el.bg(t.raised))
      .when(!on, (el) => el.hover((s) => s.bg(t.hover + "40")))
      .when(Boolean(edge), (el) => el.child(div().absolute().left(0).top(6).bottom(6).w(2).rounded(2).bg(edge)))
      .when(this.pressed === w.id && this.over !== w.id, (el) => el.opacity(0.5))
      .when(this.pressed !== null && this.over === w.id && this.pressed !== w.id, (el) => el.child(
        div().absolute().left(0).right(0).h(2).bg(t.accent)
          .when(fromIndex < i, line => line.bottom(0))
          .when(fromIndex > i, line => line.top(0)),
      ))
      .on_mouse_down("left", () => {
        this.pressed = w.id;
        this.over = w.id;
      })
      .on_mouse_move((_e, cx) => {
        const source = spaces().find(s => s.id === this.pressed);
        const over = source && (source.machine ?? null) === (w.machine ?? null) ? w.id : null;
        if (this.pressed !== null && this.over !== over) {
          this.over = over;
          cx.notify();
        }
      })
      .on_mouse_up("left", (_e, cx) => {
        const from = this.pressed;
        const over = this.over;
        this.pressed = null;
        this.over = null;
        if (from !== null && over === w.id && from !== w.id) {
          const index = spaces().findIndex(s => s.id === w.id);
          if (index !== -1) run("space.move", { id: from, index: index + 1 });
        } else if (from === w.id) run("space.select", { id: w.id });
        cx.notify();
      })
      .on_mouse_down("right", () => this.menu(w))
      .on_hover((hover, cx) => {
        if (hover) this.hot = w.id;
        else if (this.hot === w.id) this.hot = null;
        cx.notify();
      })
      .child(h_flex().gap(7).items_center()
        // A space is a folder: its colour goes in the stroke, not in a block of fill.
        .child(svg("mods/workspace-chrome/folder.svg").size(15).flex_none().text_color(fill))
        .child(div().flex_1().min_w(0).truncate().text_size(14).font_semibold().text_color(t.foreground).child(w.name)))
      .child(h_flex().gap(5).mt(5).items_center().text_size(10.5).text_color(t.muted)
        .child(svg("mods/workspace-chrome/branch.svg").size(11).flex_none().text_color(t.dim))
        .when(Boolean(tail), (el) => el.child(div().min_w(0).truncate().child(tail)))
        .when(!g, (el) => el.child(div().text_color(t.dim).child("not a repo")))
        .when((g?.ahead ?? 0) > 0, (el) => el.child(div().flex_none().text_color(t.ansi2).child(`\u2191${g.ahead}`)))
        .when((g?.behind ?? 0) > 0, (el) => el.child(div().flex_none().text_color(t.ansi1).child(`\u2193${g.behind}`))))
      .child(h_flex().gap(5).mt(6).h(16).items_center()
        .when(Boolean(agent), (el) => el.child(h_flex().gap(5).items_center()
          .when(Boolean(glyphOf(agent)), (el) => el.child(glyphOf(agent)))
          .when(!glyphOf(agent), (el) => el.child(div().size(16).flex_none().rounded(8).bg(fill).flex().items_center().justify_center().text_size(9).font_bold().text_color("#04120A").child([...(agent.space_name ?? w.name)][0]?.toUpperCase() ?? "?")))
          .child(div().min_w(0).truncate().text_size(10).text_color(agent.status === "blocked" ? t.blocked : t.dim).child(who))))
        .when(!agent && (on || this.hot === w.id), (el) => el.child(div().text_size(10).text_color(t.dim).child("no agents"))));
  }
""".splitlines()

# The status bar's own clock, load segment and inline probe, inserted as whole methods so
# the rules that add them stay one line of `find`: upstream's render() is left in place and
# only gains two children. The clock lines are merged into the class-anchor rule at patch
# time by with_status_clock, because the probe's source comes from the embedded bundle,
# which is defined later in this module than RULES: a rule text built at import time would
# raise NameError. Both helpers run only when patch_base runs, never at import time.
def status_clock() -> list[str]:
    """The clock constants plus the probe's source, as one long JS string (PROBE).

    Built at patch time, never at import: EMBEDDED_RESOURCES is defined later in
    this module than RULES, so running it from a rule table would raise NameError.
    `json.dumps` turns the source into a double-quoted, ASCII-safe single line.
    """
    source = embedded_resource("mods/workspace-status-green/metrics.py").decode("utf-8")
    return [
        "// How often the host is asked for its load. Every tick redraws the whole window,",
        "// so it stays slower than the figure is worth: the bar is a glance, not a graph.",
        "const TICK = 5000;",
        "// A figure at or above this is high and takes the warning colour, as Ovis counts it.",
        "const HIGH = 85;",
        "// The probe's source, carried inside the mod: a space on another machine runs it",
        "// there through exec's `on`, so nothing has to be installed on that machine.",
        f"const PROBE = {json.dumps(source)};",
        "// A hairline between the bar's groups, as the rest of the chrome separates them.",
        "const divider = (t) => div().w(1).h(12).flex_none().bg(t.border);",
        "// Inside a group the gap is tight; the dividers do the separating.",
        "const GAP = 8;",
        "",
    ]


def with_status_clock(name: str, rules: list[tuple]) -> list[tuple]:
    """Merge the clock constants and the probe into the class-anchor rule (patch time only)."""
    if name != "workspace-status":
        return rules
    merged = []
    for search, replace, expected in rules:
        if isinstance(search, list) and search and "WorkspaceStatus extends View" in search[0]:
            replace = [*status_clock(), *replace]
        merged.append((search, replace, expected))
    return merged

STATUS_METHODS = """  init(_props, cx) {
    // The last reading survives the redraw, so only the timer pays for a new one.
    this.load = shared("status.load") ?? null;
    this.refresh(cx);
    cx.timer.every(TICK, cx => this.refresh(cx));
  }

  // CPU, memory and disk come from a process: a mod sees no filesystem of its own
  // and the core has no stats command. The probe's source rides inside the mod as
  // PROBE, so a space on another machine measures its own host: exec's `on` sends
  // the run there under the interpreter that machine actually has — `python3` on
  // Linux, `python` where only that name exists, whichever answered last time first.
  async refresh(cx) {
    if (this.busy) return;
    const space = spaces().find(s => s.active);
    this.busy = true;
    try {
      const options = { timeout: 8000 };
      if (space?.machine) options.on = space.machine;
      // The interpreter is the space's machine's, not the app's window: the name that
      // worked last time first (shared("status.python")), then the neutral order.
      // Deduplicated, so a cached name that fails is not tried again from the fallback.
      const cached = shared("status.python");
      const names = [cached, "python3", "python"].filter((name, i, all) => name && all.indexOf(name) === i);
      for (const python of names) {
        const r = await exec(python, ["-c", PROBE, space?.folder ?? ""], options).catch(() => null);
        if (!r || r.code !== 0) continue;
        let load;
        try {
          load = JSON.parse(r.stdout);
        } catch {
          continue;
        }
        // Cache the name that worked, direct for the next tick.
        if (python !== cached) setShared("status.python", python);
        // Every write re-renders all the mods: identical figures cost nothing.
        if (["cpu", "mem", "disk"].every(k => load[k] === (this.load ?? {})[k])) return;
        this.load = load;
        setShared("status.load", load);
        cx.notify();
        return;
      }
    } finally {
      this.busy = false;
    }
  }

  // `~` under home: the bar is one line, not a filesystem browser. The separator matters:
  // `/home/ana-2` is not under `/home/ana`.
  short(space) {
    const folder = space?.folder;
    if (!folder) return "";
    const base = home();
    if (!base) return folder;
    return folder === base ? "~" : folder.startsWith(`${base}/`) ? `~${folder.slice(base.length)}` : folder;
  }

  // A figure the probe could not take is left out, and a reading without a single one is
  // not a group: the bar drops it with its divider instead of drawing an empty slot.
  hasFigures() {
    const load = this.load ?? {};
    return ["cpu", "mem", "disk"].some(k => typeof load[k] === "number");
  }

  // "CPU 12% · Memory 34% · Disk 51%", a high figure in the warning colour.
  figures(t) {
    const load = this.load ?? {};
    const shown = [["CPU", load.cpu], ["Memory", load.mem], ["Disk", load.disk]]
      .filter(([, value]) => typeof value === "number");
    if (!shown.length) return null;
    const row = h_flex().id("status-load").gap(6).items_center();
    return shown.reduce((acc, [name, value], i) => acc
      .when(i > 0, el => el.child(div().text_color(t.dim).child("·")))
      .child(h_flex().gap(4).items_center()
        .child(div().child(name))
        .child(div().text_color(value >= HIGH ? t.blocked : t.muted).child(`${Math.round(value)}%`))), row);
  }

""".splitlines()

# A pure colour remap replaces every occurrence and refuses only when it disappears.
ANY = "any"

RULES: dict[str, list[tuple[str, str, int]]] = {
    "agents": [
        (".bg(t.selected)", ".bg(t.raised)", ANY),
        (".bg(t.chrome)", ".bg(t.surface)", ANY),
        (
            [
            "export default class Agents extends View {",
        ],
            [
            "// gentle-shell runs pi underneath, so neither the program nor any single field gives it",
            "// away: look at everything the core knows about the terminal (argv is the command line).",
            "const GENTLE = /gentle[- ]?shell/i;",
            "const gentleTerm = (t) => GENTLE.test([t?.title, t?.name, t?.template, t?.program?.name, ...(t?.argv ?? [])].filter(Boolean).join(\" \"));",
            "const gentleShell = (a, all) => gentleTerm(a) || (all ?? []).some((t) => t.address === a?.address && gentleTerm(t));",
            "// The rose always marks it; the brand color only while it is the focused agent.",
            "function agentIcon(a, size, color, all) {",
            "  if (gentleShell(a, all)) return svg(\"mods/agents-green/gentle-shell.svg\").size(size).flex_none().text_color(a?.focused ? \"#FF00E5\" : color);",
            "  return icon(a.program, size, color);",
            "}",
            "",
            "export default class Agents extends View {",
        ],
            1,
        ),
        (
            [
            "const pic = icon(a.program, 16, t.foreground);",
        ],
            [
            "const pic = agentIcon(a, 16, a.focused ? t.foreground : t.muted, all);",
        ],
            1,
        ),
        (
            [
            "openOverlay({ mod: \"agents\", kind: \"popup\", width: 200, height: 140, props: { sortMenu: true } }))",
        ],
            [
            "openOverlay({ mod: \"agents-green\", kind: \"popup\", width: 200, height: 140, props: { sortMenu: true } }))",
        ],
            1,
        ),
        (
            [
            "  { id: \"grouped\", label: \"Grouped by space\", icon: \"layers\" },",
        ],
            [
            "  { id: \"grouped\", label: \"Grouped by space\", icon: \"layers\" },",
            "  { id: \"zones\", label: \"Zones\", icon: \"panel-left\" },",
        ],
            1,
        ),
        # The clock reads the seconds while an agent works. A working or blocked card is
        # redrawn every second, so `1:05` moves; a quiet card keeps the mod's 30 s tick,
        # where seconds would jump from `12` to `42` and read as a lie. Stopwatch shape
        # rather than `1m 05s`: fewer glyphs for the same information in a narrow card.
        (
            [
            "function duration(ms) {",
        ],
            [
            "// Seconds only where the 1 s tick keeps them honest: working and blocked cards.",
            "function duration(ms, fine = false) {",
        ],
            1,
        ),
        # `Math.floor` throughout: the shipped `Math.round` printed `60s` for the last half
        # second of the first minute, and `0:60` would be worse.
        (
            [
            "  const m = Math.floor(ms / 60000);",
            "  if (m < 1) return \"<1m\";",
            "  if (m < 60) return `${m}m`;",
            "  const h = Math.floor(m / 60);",
            "  return h < 24 ? `${h}h` : `${Math.floor(h / 24)}d`;",
        ],
            [
            "  const s = Math.floor(ms / 1000);",
            "  const m = Math.floor(s / 60);",
            "  const two = (n) => String(n).padStart(2, \"0\");",
            "  if (m < 60) {",
            "    if (!fine && m >= 1) return `${m}m`;",
            "    return `${two(m)}:${two(s % 60)}`;",
            "  }",
            "  const h = Math.floor(m / 60);",
            "  if (h < 24) return fine ? `${two(h)}:${two(m % 60)}:${two(s % 60)}` : `${h}h`;",
            "  return `${Math.floor(h / 24)}d`;",
        ],
            1,
        ),
        (
            [
            "    setAgentOrder(list.map((a) => a.address));",
        ],
            [
            "    // Zones: what needs you first, then what works, then the quiet rest.",
            "    const zoneBlocked = list.filter((a) => a.status === \"blocked\");",
            "    const zoneWorking = list.filter((a) => a.status === \"working\");",
            "    const zoneQuiet = list.filter((a) => a.status !== \"blocked\" && a.status !== \"working\");",
            "    const zoneList = sort.id === \"zones\" ? [...zoneBlocked, ...zoneWorking, ...zoneQuiet] : list;",
            "    setAgentOrder(zoneList.map((a) => a.address));",
        ],
            1,
        ),
        (
            [
            "    const rows = collapsed",
            "      ? list.flatMap(withKids)",
            "      : groups.flatMap((g) => [header(g), ...(this.folded.has(g.id) ? [] : g.members.flatMap(withKids))]);",
        ],
            [
            "    // Zones: a card per agent, its time the largest thing in it. Only what needs you and",
            "    // what works gets a zone; the rest folds into one row until you open it.",
            "    const activity = (a) => {",
            "      const tab = tabs.get(a.tab);",
            "      const host = showMachine ? (a.address.includes(\"/\") ? a.address.split(\"/\")[0] : \"local\") : null;",
            "      const about = leads.get(a.tab)?.branch ?? (tab?.named ? tab.name : null);",
            "      const what = [host, about].filter(Boolean).join(\" \\u00b7 \");",
            "      return what || null;",
            "    };",
            "    const zoneTag = (text, color, count) => h_flex()",
            "      .w_full().px(14).pt(12).pb(4).flex_none().gap(6).items_center()",
            "      .child(div().text_size(11).font_semibold().text_color(color).child(text.toUpperCase()))",
            "      .child(div().text_size(11).text_color(t.dim).child(String(count)));",
            "    const card = (a) => {",
            "      const st = a.status ?? \"idle\";",
            "      const color = t[st] ?? t.dim;",
            "      const loud = st === \"working\" || st === \"blocked\";",
            "      const pic = agentIcon(a, 22, a.focused ? t.foreground : t.muted, all);",
            "      const what = activity(a);",
            "      return v_flex()",
            "        .id(`zone-${a.address}`)",
            "        .mx(10).mb(6).px(12).pt(10).pb(11)",
            "        .rounded(4)",
            "        .border_l(2).border_color(color)",
            "        .bg(color + (a.focused ? \"1A\" : \"0D\"))",
            "        .cursor_pointer()",
            "        .hover((s) => s.bg(t.hover))",
            "        .on_click(() => run(\"pane.focus\", { pane: a.pane }))",
            "        .child(h_flex().gap(7).items_center()",
            "          .when(Boolean(pic), (el) => el.child(div().flex_none().child(pic)))",
            "          .child(div().flex_1().min_w(0).truncate().text_size(15).font_semibold().text_color(t.foreground).child(a.space_name || label(a)))",
            "          .when(st === \"working\", (el) => el.child(svg(\"mods/workspace-chrome/spinner.svg\").size(12).flex_none().text_color(t.working).spin(900)))",
            "          .child(div().flex_none().text_size(loud ? 14 : 13).font_medium().text_color(loud ? color : t.dim).child(duration(now - this.since(a), loud))))",
            "        .when(Boolean(what), (el) => el.child(div().mt(6).pl(29).min_w(0).truncate().text_size(12).text_color(t.muted).child(what)));",
            "    };",
            "    const zoneRows = () => {",
            "      const rows = [];",
            "      if (zoneBlocked.length) rows.push(zoneTag(\"Needs you\", t.blocked, zoneBlocked.length), ...zoneBlocked.map(card));",
            "      if (zoneWorking.length) rows.push(zoneTag(\"Now\", t.working, zoneWorking.length), ...zoneWorking.map(card));",
            "      if (zoneQuiet.length) {",
            "        const open = !this.folded.has(\"zone-quiet\");",
            "        rows.push(h_flex()",
            "          .id(\"zone-quiet-row\").w_full().px(14).pt(12).pb(4).flex_none().gap(6).items_center()",
            "          .cursor_pointer()",
            "          .hover((s) => s.bg(t.hover))",
            "          .on_click((_e, cx) => { open ? this.folded.add(\"zone-quiet\") : this.folded.delete(\"zone-quiet\"); cx.notify(); })",
            "          .child(div().text_size(11).font_semibold().text_color(t.dim).child(\"IDLE\"))",
            "          .child(div().text_size(11).text_color(t.dim).child(String(zoneQuiet.length)))",
            "          .child(div().flex_1())",
            "          .child(svg(`mods/workspace-chrome/chevron-${open ? \"down\" : \"right\"}.svg`).size(11).flex_none().text_color(t.dim)));",
            "        if (open) rows.push(...zoneQuiet.map(card));",
            "      }",
            "      return rows;",
            "    };",
            "    const rows = collapsed",
            "      ? list.flatMap(withKids)",
            "      : sort.id === \"zones\"",
            "        ? zoneRows()",
            "        : groups.flatMap((g) => [header(g), ...(this.folded.has(g.id) ? [] : g.members.flatMap(withKids))]);",
        ],
            1,
        ),
        (
            [
            "    cx.timer.every(30000, (cx) => cx.notify());",
        ],
            [
            "    cx.timer.every(30000, (cx) => cx.notify());",
            "    // A working agent's clock has to move: refresh every second while anything is loud.",
            "    cx.timer.every(1000, (cx) => { if (this.loud) cx.notify(); });",
        ],
            1,
        ),
        (
            [
            "      const s = a.status === \"done\" ? \"idle\" : a.status;",
            "      if (this.changed[a.address]?.s === s) continue;",
            "      this.changed[a.address] = { s, at: now };",
            "      dirty = true;",
        ],
            [
            "      const s = a.status === \"done\" ? \"idle\" : a.status;",
            "      const loud = s === \"working\" || s === \"blocked\";",
            "      const prev = this.changed[a.address];",
            "      if (prev?.s === s && prev?.loud === loud) continue;",
            "      // A loud agent swapping between working and blocked keeps its clock.",
            "      this.changed[a.address] = { s, loud, at: loud && prev?.loud ? prev.at : now };",
            "      dirty = true;",
        ],
            1,
        ),
        (
            [
            "    this.listed = new Map(list.map((a) => [a.address, a.status]));",
        ],
            [
            "    this.listed = new Map(list.map((a) => [a.address, a.status]));",
            "    // The machine only earns a line when agents are not all on the same one.",
            "    const showMachine = new Set(list.map((a) => (a.address.includes(\"/\") ? a.address.split(\"/\")[0] : \"local\"))).size > 1;",
        ],
            1,
        ),
        (
            [
            "    const now = Date.now();",
        ],
            [
            "    const now = Date.now();",
            "    this.loud = list.some((a) => a.status === \"working\" || a.status === \"blocked\");",
        ],
            1,
        ),
    ],
    "spaces": [
        (".bg(t.chrome)", ".bg(t.surface)", ANY),
        ("border_color(t.chrome)", "border_color(t.surface)", ANY),
        (".bg(t.selected)", ".bg(t.raised)", ANY),
        ('import { View, div, svg } from "gpui-kit";', 'import { View, div, svg, image } from "gpui-kit";', 1),
        # Cards instead of rows: design/spaces-panel/02-tarjetas-de-proyecto.html.
        ("import { spaces, machines, panes, run, openOverlay,",
         "import { spaces, machines, agents, panes, run, openOverlay,", 1),
        (SPACES_ANCHOR, [*SPACES_CARD, SPACES_ANCHOR], 1),
        ("    const draw = (r) => (collapsed ? this.compact(r, t) : this.row(r, t));",
         "    const draw = (r) => (collapsed ? this.compact(r, t) : this.card(r, t));", 1),
        # The monitor/server icon stays only in the rail, where it is the one thing
        # naming the machine. Expanded, the head reads like artboard 01: versalitas + filete.
        (["        .when(!collapsed, el => el.child(icon))", ""], [], 1),
        ('        .when(!collapsed, el => el.child(div().flex_1().truncate().child(m ?? "This computer"))',
         '        .when(!collapsed, el => el.child(div().flex_none().max_w(120).truncate().text_size(10).child((m ?? "This computer").toUpperCase())).child(div().flex_1().min_w(6).h(1).bg(t.border))',
         1),
    ],
    "workspace-chrome": [
        (".bg(t.chrome)", ".bg(t.surface)", ANY),
        # The brand row is the ghosthvj wordmark itself, not the shipped icon plus "Herdr".
        # `image()` keeps the artwork's own mint and neon green; `svg()` would mask it to
        # one tinted color. 177x41 is the biggest that keeps the 4.31:1 art round inside the
        # 46px brand row while leaving the search and rail buttons their room.
        ('h_flex().flex_1().gap(8).items_center().child(image("frame/welcome/herdr.png").size(20).rounded(5))'
         '.child(div().font_semibold().text_color(t.foreground).child("Herdr"))',
         'h_flex().flex_1().items_center().child(image("mods/workspace-chrome-green/ghosthvj.svg").w(177).h(41))',
         1),
    ],
    # The bottom bar: where the open pane is, its branch, the agents and, on the right, this
    # computer's load. Ovis draws the same line (CPU · Memory · Disk); Herdr has no stats
    # command, so the figures come from the clone's own probe, passed to `exec` as inline
    # source (PROBE) and run on the machine the space lives on (`exec`'s `on`); the bar shows
    # only the figures the probe could take.
    "workspace-status": [
        (".bg(t.chrome)", ".bg(t.surface)", 1),
        ('import { spaces, agents, theme, run, window, keys } from "herdr";',
         'import { spaces, agents, theme, run, window, keys, exec, home, shared, setShared } from "herdr";', 1),
        (["export default class WorkspaceStatus extends View {"],
         ["export default class WorkspaceStatusGreen extends View {"], 1),
        (["  render() {"], [*STATUS_METHODS, "  render() {"], 1),
        (['    const needs = list.filter(a => a.status === "blocked").length;'],
         ['    const needs = list.filter(a => a.status === "blocked").length;',
          '    const where = this.short(space);'], 1),
        # The bar is read as groups: machine | load | branch + agents | folder, a hairline
        # between them and a tight gap inside. Every anchor is ASCII and none touches the
        # agents line, whose wording moved in an installed mod and broke a rule that spelled it.
        # The chain gap is the room between groups: the divider sits in it, so each group
        # gets `gap` on both sides of a 1 px line. Inside a group GAP keeps the pair tight.
        ('px(14).gap(16)', 'px(14).gap(20)', 1),
        (['      .child(label(space?.machine ? "server" : "monitor", space?.machine ?? "This computer"))'],
         ['      .child(label(space?.machine ? "server" : "monitor", space?.machine ?? "This computer"))',
          '      .when(this.hasFigures(), el => el.child(divider(t)).child(this.figures(t)))',
          '      .child(divider(t))'], 1),
        # The group opens on the branch line and closes before the spacer: the agents block
        # rides inside untouched, so a base whose agents wording differs still patches.
        (['      .when(Boolean(space?.branch), el => el.child(label("branch", space.branch)))'],
         ['      .child(h_flex().gap(GAP).items_center()',
          '        .when(Boolean(space?.branch), el => el.child(label("branch", space.branch)))'], 1),
        # That group closes here; the folder closes the left side, then the spacer.
        (['      .child(div().flex_1())'],
         ['      )',
          '      .when(Boolean(where), el => el.child(divider(t)).child(h_flex().gap(GAP).items_center().child(label("folder", where))))',
          '      .child(div().flex_1())'], 1),
    ],
}

# Only the sidebar mods get the +2px text bump; the tab bar keeps upstream's sizes.
SIZE_MODS = {"agents", "spaces", "workspace-chrome"}

# Files the clone needs that the shipped mod does not have. Written into the clone on
# every refresh so a re-clone never leaves the rose without its glyph.
EXTRA_FILES: dict[str, dict[str, str]] = {
    "agents": {
        "gentle-shell.svg": (
            '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
            'fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" '
            'stroke-linejoin="round">\n'
            '  <path d="M12 3.1c3.2 0 5.7 2.2 5.7 5.1 0 3-2.5 5.1-5.7 5.1S6.3 11.2 6.3 8.2c0-2.9 2.5-5.1 5.7-5.1Z"/>\n'
            '  <path d="M12 5.4c1.8 0 3.1 1.2 3.1 2.8S13.8 11 12 11 8.9 9.8 8.9 8.2 10.2 5.4 12 5.4Z"/>\n'
            '  <circle cx="12" cy="8.2" r="1"/>\n'
            '  <path d="M12 13.3V21"/>\n'
            '  <path d="M12 16.9c-1.7 0-2.9-1-3.4-2.4"/>\n'
            '  <path d="M12 18.9c1.7 0 2.9-1 3.4-2.4"/>\n'
            '</svg>\n'
        )
    },
    # The ghosthvj wordmark (mint + neon green) that replaces the shipped brand row.
    "workspace-chrome": {
        "ghosthvj.svg": (
            '<svg xmlns="http://www.w3.org/2000/svg" width="159.38" height="36.99" viewBox="-190.88 -1802.24 '
            '10200.52 2367.12">\n'
            '  <g fill="#D7FFE8"><path transform="translate(0 0)" d="M934 -190 Q860 -92 771 -46 Q682 0 565 0 '
            'Q360 0 226 -161.5 Q92 -323 92 -573 Q92 -824 226 -984.5 Q360 -1145 565 -1145 Q682 -1145 771 -1099 '
            'Q860 -1053 934 -954 L934 -1120 L1294 -1120 L1294 -113 Q1294 157 1123.5 299.5 Q953 442 629 442 '
            'Q524 442 426 426 Q328 410 229 377 L229 98 Q323 152 413 178.5 Q503 205 594 205 Q770 205 852 128 '
            'Q934 51 934 -113 L934 -190 Z M698 -887 Q587 -887 525 -805 Q463 -723 463 -573 Q463 -419 523 '
            '-339.5 Q583 -260 698 -260 Q810 -260 872 -342 Q934 -424 934 -573 Q934 -723 872 -805 Q810 -887 698 '
            '-887 Z"/></g>\n'
            '  <g fill="#D7FFE8"><path transform="translate(1425.04 0)" d="M1298 -682 L1298 0 L938 0 L938 '
            '-111 L938 -520 Q938 -667 931.5 -722 Q925 -777 909 -803 Q888 -838 852 -857.5 Q816 -877 770 -877 '
            'Q658 -877 594 -790.5 Q530 -704 530 -551 L530 0 L172 0 L172 -1556 L530 -1556 L530 -956 Q611 -1054 '
            '702 -1100.5 Q793 -1147 903 -1147 Q1097 -1147 1197.5 -1028 Q1298 -909 1298 -682 Z"/></g>\n'
            '  <g transform="translate(2539.76 -1979.73) scale(21.455238)"><path fill="#39FF14" '
            'fill-rule="evenodd" d="M18 84 L18 50 A32 32 0 0 1 82 50 L82 84 Q71.3 95 60.7 84 Q50 95 39.3 84 '
            'Q28.7 95 18 84 Z M32 46 H42 V58 H32 Z M58 46 H68 V58 H58 Z"/></g>\n'
            '  <g fill="#D7FFE8"><path transform="translate(4398.56 0)" d="M1047 -1085 L1047 -813 Q932 -861 '
            '825 -885 Q718 -909 623 -909 Q521 -909 471.5 -883.5 Q422 -858 422 -805 Q422 -762 459.5 -739 Q497 '
            '-716 594 -705 L657 -696 Q932 -661 1027 -581 Q1122 -501 1122 -330 Q1122 -151 990 -61 Q858 29 596 '
            '29 Q485 29 366.5 11.5 Q248 -6 123 -41 L123 -313 Q230 -261 342.5 -235 Q455 -209 571 -209 Q676 '
            '-209 729 -238 Q782 -267 782 -324 Q782 -372 745.5 -395.5 Q709 -419 600 -432 L537 -440 Q298 -470 '
            '202 -551 Q106 -632 106 -797 Q106 -975 228 -1061 Q350 -1147 602 -1147 Q701 -1147 810 -1132 Q919 '
            '-1117 1047 -1085 Z"/></g>\n'
            '  <g fill="#D7FFE8"><path transform="translate(5576.6 0)" d="M563 -1438 L563 -1120 L932 -1120 '
            'L932 -864 L563 -864 L563 -389 Q563 -311 594 -283.5 Q625 -256 717 -256 L901 -256 L901 0 L594 0 '
            'Q382 0 293.5 -88.5 Q205 -177 205 -389 L205 -864 L27 -864 L27 -1120 L205 -1120 L205 -1438 L563 '
            '-1438 Z"/></g>\n'
            '  <g fill="#39FF14"><path transform="translate(6514.64 0)" d="M1298 -682 L1298 0 L938 0 L938 '
            '-111 L938 -520 Q938 -667 931.5 -722 Q925 -777 909 -803 Q888 -838 852 -857.5 Q816 -877 770 -877 '
            'Q658 -877 594 -790.5 Q530 -704 530 -551 L530 0 L172 0 L172 -1556 L530 -1556 L530 -956 Q611 -1054 '
            '702 -1100.5 Q793 -1147 903 -1147 Q1097 -1147 1197.5 -1028 Q1298 -909 1298 -682 Z"/></g>\n'
            '  <g fill="#39FF14"><path transform="translate(7931.68 0)" d="M31 -1120 L389 -1120 L668 -346 '
            'L946 -1120 L1305 -1120 L864 0 L471 0 L31 -1120 Z"/></g>\n'
            '  <g fill="#39FF14"><path transform="translate(9225.72 0)" d="M172 -1120 L530 -1120 L530 -20 '
            'Q530 205 422 323.5 Q314 442 109 442 L-68 442 L-68 207 L-6 207 Q96 207 134 161 Q172 115 172 -20 '
            'L172 -1120 Z M172 -1556 L530 -1556 L530 -1264 L172 -1264 L172 -1556 Z"/></g>\n'
            '</svg>\n'
        )
    },
}

# Sidebar text is 13px upstream and reads small; every size goes up ~2px.
# A size missing from this map is reported and left alone, so a new upstream
# size shows up as a question instead of a silent gap.
SIZE_MAP: dict[str, str] = {
    "10": "11.5",
    "10.5": "12",
    "11": "13",
    "11.5": "13.5",
    "12": "14",
    "12.5": "14.5",
    "12.8": "14.8",
    "13": "15",
    "13.5": "15.5",
}

SIZE_RE = re.compile(r"text_size\((\d+(?:\.\d+)?)\)")
CLONE_SUFFIX = "-green"

# Helper files the clone runs as a process, which the shipped mod does not have. They are
# written into the clone on every refresh (a probe is a program, not a one-line string);
# the status bar also carries its probe's source inline in main.js as PROBE, so it can run
# on another machine -- with_status_clock builds that literal from the same embedded copy.
PROBE_FILES: dict[str, dict[str, str]] = {
    "agents": {"activity-probe.js": "mods/agents-green/activity-probe.js"},
    "workspace-status": {"metrics.py": "mods/workspace-status-green/metrics.py"},
}

# The personalization's own files, bundled so a clean Herdr home can be set up from
# this script alone. Grouped under the names `--only` accepts. A missing file is
# written and reported as created; a file that differs from the bundled copy is
# never overwritten without `--force`, because these are files the user edits by hand.
ASSET_GROUPS: dict[str, tuple[str, ...]] = {
    "layout": ("layouts/my-green.json",),
    "themes": ("themes/verde-neon-cyber.json", "themes/verde-neon-elegant.json"),
    "settings": ("settings.json",),
    # The file editor is ours, not a clone: its three files ship in the bundle and
    # install next to the layouts/themes on a clean home. `main.test.mjs` stays in
    # the checkout; Herdr regenerates nothing inside a mod it did not install, so
    # these three are plain bundled files with the same rules as every other asset
    # (created when missing, never overwritten without `--force`).
    "editor": ("mods/editor-green/main.js", "mods/editor-green/mod.json", "mods/editor-green/index.js"),
    # The preview mod is ours in the same way: its three files ship in the bundle
    # and install next to the editor's, under the same rules.
    "preview": ("mods/preview-green/main.js", "mods/preview-green/mod.json", "mods/preview-green/index.js"),
}
ASSETS: tuple[str, ...] = tuple(rel for rels in ASSET_GROUPS.values() for rel in rels)

# The GitHub panel is not cloned and not bundled: it is downloaded from
# alarboulletmarin/herdr-github and must stay where it sits (the layout binds mod:
# "github", there is no github-green). Instead, a plain run -- or `--only github` --
# re-applies two small local fixes to `mods/github/main.js`, so they survive a fresh
# download from upstream even if the PRs never merge.
#
# better-files (munza/herdr-mods, Apache-2.0, verified against upstream 1.7.0) is
# the second such mod, and the only one of munza's this layout mounts whose files
# are patched in place: a plain run -- or `--only better-files` -- adds the one
# thing it cannot know about, our editor mod. Both tables feed `plan_external`
# through EXTERNAL_MODS below.
#
# Each entry in an optional mod's patch table is (patch name, search, replace,
# expected occurrences, fix markers): the search is the upstream text to replace,
# the expected count is exactly how often it must appear in the upstream file (every
# search here is verified unique in upstream 1.7.0, and still ASCII), and
# the markers are what counts as "the fix is already there" -- our replace, or the
# wording upstream PR #6 uses if it is merged. "Already there" is checked first, so
# a patch whose replace still contains its anchor (like the Edit button's, or the
# menu entry's) never
# gets applied twice. A file that matches none of the shapes is not ours to guess:
# the run reports it, leaves the file alone and keeps exit 0, because the mod is
# optional.
GITHUB_REL = Path("mods/github/main.js")
GITHUB_PATCHES: tuple[tuple[str, str, str, int, tuple[str, ...]], ...] = (
    # Upstream returned before reading the remote whenever the space had a machine
    # (`if (!cwd || on) return;`), so a terminal on WSL or any other machine always
    # showed "No repository": `repoOf(cwd, on)` already passes `on` to exec, so the
    # only thing to bail on is a missing cwd. alarboulletmarin/herdr-github#6.
    ("follow (PR #6)",
     "if (!cwd || on) return;",
     "if (!cwd) return; // a space on a machine has a folder too: repoOf reads it through `on`",
     1,
     ("if (!cwd) return;",)),
    # The upstream `issues` mod (since retired) used the same `spaces`/`repos`
    # localStorage keys with an incompatible {repo, on} value: the last one to write
    # left the other with an empty panel. Prefixed keys never collide.
    ('remembered("repos")',  'remembered("repos")',  'remembered("github.repos")',  1, ('remembered("github.repos")',)),
    ('remembered("spaces")', 'remembered("spaces")', 'remembered("github.spaces")', 1, ('remembered("github.spaces")',)),
    ('keep("repos",',        'keep("repos",',        'keep("github.repos",',        1, ('keep("github.repos",',)),
    ('keep("spaces",',       'keep("spaces",',       'keep("github.spaces",',       1, ('keep("github.spaces",',)),
)

# An import patch is not a string rule because the exact list of names an
# installed file imports is a version trap: better-files 1.7.0 ships
# `readTextFile, setShared, shared, theme, window`, the user's 1.5.1 install has
# `appHome, exec, focused, layout, panes, readTextFile, setShared, shared, theme`,
# and any rule pinned to one of those lists refuses the other. The rule instead
# names the one name that must join the list.
class HerdrImportPatch(NamedTuple):
    """A patch that adds one name to the file's `import { … } from "herdr";` line.

    `name` is what the report calls it (`run import`); `import_name` is the name
    that joins the list (`run`). Version independent: whatever names the
    installed file already imports, the name lands among them sorted
    case-insensitively, so a re-run is a no-op and the diff is one word. A file
    without a single such line is a shape the script does not guess: reported as
    changed shape, file left alone.
    """
    name: str
    import_name: str


HERDR_IMPORT_RE = re.compile(r'^import \{ ([^{}]*) \} from "herdr";', re.MULTILINE)


def herdr_import_add(text: str, import_name: str) -> tuple[str, str]:
    """Add `import_name` to the text's herdr import, sorted case-insensitively.

    The line is found exactly — `^import { <names> } from "herdr";` — and only
    the part up to the `;` is replaced, so CRLF and any line ending the file
    uses stay untouched. Outcome: "already" when the name is in the list (the
    text is returned byte for byte), "added" when the list gained it, or
    "missing" when there is no such line (or more than one: a shape the script
    does not guess).
    """
    matches = list(HERDR_IMPORT_RE.finditer(text))
    for match in matches:
        if import_name in (name.strip() for name in match.group(1).split(",")):
            return text, "already"
    if len(matches) != 1:
        return text, "missing"
    names = [name.strip() for name in matches[0].group(1).split(",") if name.strip()]
    names.append(import_name)
    names.sort(key=str.casefold)
    new_line = f'import {{ {", ".join(names)} }} from "herdr";'
    return text.replace(matches[0].group(0), new_line, 1), "added"


# The better-files file tree, exactly like the GitHub panel: downloaded from
# munza/herdr-mods, never vendored, and bound by its upstream name in the layout (`
# stack` node `files`), so there is no better-files-green clone. The Edit and Ver
# actions live in two files, two patch pairs each:
#
#   * `mods/better-files/views/viewer.js`, the read-only preview's action bar:
#
#     - `run` joins the `herdr` import, because the button issues
#       `run("tab.new", ...)`. The rule is version independent: it is a
#       HerdrImportPatch, which adds the name to whatever
#       `import { … } from "herdr";` line the installed file already has and
#       keeps the list sorted case-insensitively. Exact upstream name lists are
#       a version trap: upstream 1.7.0 imports `readTextFile, setShared, shared,
#       theme, window`, the user's 1.5.1 install imports
#       `appHome, exec, focused, …`, and a rule pinned to one refused to patch
#       the other. A file whose `herdr` import is missing or unreadable is a
#       shape the script does not guess: the rule is reported as changed shape
#       and the file is left alone.
#     - The action bar built inside `viewerActions()` gains two TextButtons
#       before the one it already builds for external editors: Edit for
#       `editor-green` and Ver for `preview-green`. The rule is an insertion
#       before the bar's last `.when`, anchored on that chain line; each replace
#       carries the anchor last, so the file keeps its shape and the buttons
#       land between the preview controls and the editors list, Edit first. The
#       anchor is verified unique in upstream 1.7.0.
#
#   * `mods/better-files/views/context-menu.js`, the file row's right-click
#     menu, whose entries are plain object literals in `menuItems(target)` with
#     `const file = { path: target.path, root: target.root, on: target.on };`
#     in scope two lines above the first of them:
#
#     - the same HerdrImportPatch("run import", "run"): the menu entry issues
#       `run("tab.new", ...)` too, and the typed rule is the only import rule
#       this file needs (no name list is pinned anywhere).
#     - The `Edit` entry, inserted right after the `open-tab` entry. The search
#       is the whole one-line literal
#       `{ id: "open-tab", label: "Open in new tab", run: ... }`, expected
#       exactly once, and each replace carries that same line first, so the
#       file's own structure stays as upstream wrote it; the Ver entry lands
#       between `open-tab` and `Edit`. The markers `id: "edit",` and
#       `id: "preview",` appear nowhere upstream, so marker-first also keeps a
#       re-run a no-op.
#
# Nothing else in either view changes: the click that opens the read-only
# preview in the centre pane stays byte for byte what upstream ships.
BETTER_FILES_REL = Path("mods/better-files/views/viewer.js")
BETTER_FILES_MENU_REL = Path("mods/better-files/views/context-menu.js")
BETTER_FILES_EDIT_BUTTON = [
    "      .when(Boolean(file), (el) =>",
    "        el.child(",
    "          TextButton({",
    '            id: "viewer-edit",',
    '            label: "Edit",',
    "            onClick: () =>",
    '              run("tab.new", {',
    "                space: this.viewerEntry()?.space ?? this.viewerSpace,",
    '                name: baseName(file.path),',
    '                mod: "editor-green",',
    "                props: { file: file.path, on: file.on ?? null },",
    "              }),",
    "          }),",
    "        ),",
    "      )",
]
# The Ver button: the same shape as the Edit button, one field changed -- the tab
# opens the `preview-green` mod instead. Same anchor, same marker-first rule.
BETTER_FILES_PREVIEW_BUTTON = [
    "      .when(Boolean(file), (el) =>",
    "        el.child(",
    "          TextButton({",
    '            id: "viewer-preview",',
    '            label: "Ver",',
    "            onClick: () =>",
    '              run("tab.new", {',
    "                space: this.viewerEntry()?.space ?? this.viewerSpace,",
    "                name: baseName(file.path),",
    '                mod: "preview-green",',
    "                props: { file: file.path, on: file.on ?? null },",
    "              }),",
    "          }),",
    "        ),",
    "      )",
]
BETTER_FILES_PATCHES: tuple[HerdrImportPatch
                            | tuple[str, str, list[str] | str, int, tuple[str, ...]], ...] = (
    HerdrImportPatch("run import", "run"),
    ("Edit button",
     "      .when(editors.length > 0, (el) =>",
     [*BETTER_FILES_EDIT_BUTTON, "      .when(editors.length > 0, (el) =>"],
     1,
     ('id: "viewer-edit",',)),
    ("Ver button",
     "      .when(editors.length > 0, (el) =>",
     [*BETTER_FILES_PREVIEW_BUTTON, "      .when(editors.length > 0, (el) =>"],
     1,
     ('id: "viewer-preview",',)),
)

# The better-files context menu (`views/context-menu.js`), the row's right-click
# menu: the same two-shape pattern as the viewer above -- the typed `run` import
# plus two insertions, this time after the `open-tab` entry the menu leads with.
# The name passed to the new tab is computed inline (`file.path.split("/").pop()`)
# on purpose: the menu file has no `baseName` helper of its own, and the entry
# should not depend on one.
BETTER_FILES_MENU_PATCHES: tuple[HerdrImportPatch
                                | tuple[str, str, list[str] | str, int, tuple[str, ...]], ...] = (
    HerdrImportPatch("run import", "run"),
    ("Edit menu entry",
     '        { id: "open-tab", label: "Open in new tab", run: (cx) => this.openInNewTab(file, cx) },',
     ['        { id: "open-tab", label: "Open in new tab", run: (cx) => this.openInNewTab(file, cx) },',
      '        {',
      '          id: "edit",',
      '          label: "Edit",',
      '          run: () =>',
      '            run("tab.new", {',
      '              name: file.path.split("/").pop(),',
      '              mod: "editor-green",',
      '              props: { file: file.path, on: file.on ?? null },',
      '            }),',
      '        },'],
     1,
     ('id: "edit",',)),
    ("Ver menu entry",
     '        { id: "open-tab", label: "Open in new tab", run: (cx) => this.openInNewTab(file, cx) },',
     ['        { id: "open-tab", label: "Open in new tab", run: (cx) => this.openInNewTab(file, cx) },',
      '        {',
      '          id: "preview",',
      '          label: "Ver",',
      '          run: () =>',
      '            run("tab.new", {',
      '              name: file.path.split("/").pop(),',
      '              mod: "preview-green",',
      '              props: { file: file.path, on: file.on ?? null },',
      '            }),',
      '        },'],
     1,
     ('id: "preview",',)),
)

# The optional third-party mods patched in place: how main() and the `--only`
# choices see them. `noun` is the wording inside the "not installed" state for a
# home without the mod -- like the file itself, the panel is optional. `files`
# pairs every file the mod is patched on with its own patch table: github is a
# one-file row, better-files spans two, and each file is planned (and written)
# apart, so a file the installed mod does not ship is a warning for that file
# while the others are still patched.
EXTERNAL_MODS: dict[str, dict[str, object]] = {
    "github": {"noun": "panel", "files": ((GITHUB_REL, GITHUB_PATCHES),)},
    "better-files": {"noun": "file tree",
                     "files": ((BETTER_FILES_REL, BETTER_FILES_PATCHES),
                               (BETTER_FILES_MENU_REL, BETTER_FILES_MENU_PATCHES))},
}

# Bump on every change: a stale copy silently regenerates older clones, which is how
# the rose and the sort modes disappeared once. Compare it in the header before trusting a run.
VERSION = "1.24"
BACKUP_DIR_NAME = "mod-backups"
# `agents-green.bak-20261115-191951`, the shape an earlier version wrote into mods/.
BACKUP_RE = re.compile(r"\.bak-\d{8}-\d{6}$")


# --- output ----------------------------------------------------------------
# Colour is on only for a terminal: piped output stays plain so logs and diffs
# keep working. NO_COLOR and --no-color turn it off too.
COLOR = True


def paint(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if COLOR else text


def dim(t: str) -> str:
    return paint("2", t)


def bold(t: str) -> str:
    return paint("1", t)


def green(t: str) -> str:
    return paint("32", t)


def yellow(t: str) -> str:
    return paint("33", t)


def cyan(t: str) -> str:
    return paint("36", t)


def red(t: str) -> str:
    return paint("31", t)


def field(label: str, value: str, width: int = 8) -> str:
    return f"  {dim(label.ljust(width))}{value}"


def short(text: str, width: int) -> str:
    one = " ".join(str(text).split())
    return one if len(one) <= width else one[: width - 1] + "\u2026"


def show_mod(r: dict) -> None:
    """One mod, as a small block: rules, sizes, patch size, and what happened."""
    print(f"  {bold(cyan(r['mod']))} {dim('->')} {r['clone']}")
    for search, replace, count in r["rules"]:
        added = replace.count("\n")
        right = f"+{added} lines" if added else short(replace, 34)
        print(f"    {dim('rule')} {short(search, 46).ljust(46)} {dim('->')} {right.ljust(34)} {green(str(count))}")
    if r["bumps"]:
        extra = f", not in map: {' '.join(r['unknown'])}" if r["unknown"] else ""
        print(f"    {dim('size')} {r['sizes']} bumped{extra}")
    else:
        print(f"    {dim('size')} untouched (the tab bar keeps upstream's sizes)")
    print(f"    {dim('patch')} {r['delta']} lines vs upstream \u00b7 {r['syntax']} {green('ok')}")
    print(f"    {dim('state')} {r['state']}")


def show_failure(name: str, message: str) -> None:
    print(f"  {bold(cyan(name))} {dim('->')} {red('refused')}")
    for line in str(message).splitlines():
        print(f"    {red(line)}")
    print()


def show_warning(name: str, message: str) -> None:
    """Like a refusal, but in yellow and never one that counts against the exit code."""
    print(f"  {bold(cyan(name))} {dim('->')} {yellow('warning')}")
    for line in str(message).splitlines():
        print(f"    {yellow(line)}")
    print()


class Refused(Exception):
    """A rule or file check failed; nothing matching is written."""


def show_asset(r: dict) -> None:
    """One bundled file, as a small block: where it lands and what happened to it."""
    print(f"  {bold(cyan(r['asset']))}")
    for name, status in r.get("patches", ()):
        print(f"    {dim('patch')} {name.ljust(22)} {status}")
    print(f"    {dim('state')} {r['state']}")


def read_raw(path: Path) -> str:
    """Read text without touching line endings (the shipped mods are CRLF)."""
    with open(path, encoding="utf-8", newline="") as fh:
        return fh.read()


def write_raw(path: Path, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def _match_lines(text: str, needle: str, limit: int = 6) -> str:
    """Where a rule matched: a count mismatch has to be actionable on its own."""
    if not needle:
        return ""
    lines, start = [], 0
    while len(lines) < limit:
        at = text.find(needle, start)
        if at < 0:
            break
        lines.append(str(text.count("\n", 0, at) + 1))
        start = at + len(needle)
    return ", ".join(lines)


def _text(value, eol: str) -> str:
    """A rule side is either a string (with optional {{eol}}) or a list of lines."""
    if isinstance(value, list):
        return eol.join(value)
    return value.replace("{{eol}}", eol)


def apply_rules(text: str, rules: list[tuple[str, str, int]], name: str, *, eol: str | None = None) -> tuple[str, list[str]]:
    report: list[str] = []
    if eol is None:
        eol = "\r\n" if "\r\n" in text else "\n"
    original = text
    for search, replace, expected in rules:
        replace = _text(replace, eol)
        search = _text(search, eol)
        found = text.count(search)
        if expected == ANY:
            if not found:
                raise Refused(f"{search!r} no longer appears (upstream changed; update RULES before re-cloning)")
        elif found != expected:
            # Report against the installed file: earlier rules may have moved its lines.
            where = _match_lines(original, search)
            raise Refused(
                f"expected {expected} of {search!r}, found {found}"
                + (f" at line{'s' if ',' in where else ''} {where}" if where else "")
                + " (upstream changed; update RULES before re-cloning)"
            )
        text = text.replace(search, replace)
        report.append((search, replace, found))
    return text, report


def bump_sizes(text: str) -> tuple[str, dict[str, int], set[str]]:
    """Bump every text_size() in a single pass, so a mapped value never cascades."""
    counts: dict[str, int] = {}
    unknown: set[str] = set()

    def repl(match: re.Match[str]) -> str:
        old = match.group(1)
        new = SIZE_MAP.get(old)
        if new is None:
            unknown.add(old)
            return match.group(0)
        counts[old] = counts.get(old, 0) + 1
        return f"text_size({new})"

    return SIZE_RE.sub(repl, text), counts, unknown


def syntax_ok(text: str) -> tuple[bool, str]:
    """Validate the generated entry point without creating files (including dry runs)."""
    node = shutil.which("node")
    if node:
        result = subprocess.run([node, "--input-type=module", "--check"],
                                input=text.encode("utf-8"), capture_output=True)
        if result.returncode:
            message = (result.stderr or result.stdout).decode("utf-8", errors="replace").splitlines()
            return False, next((line.strip() for line in message if "SyntaxError:" in line), "node --check failed")
        return True, "node --check"
    for opener, closer in (("{", "}"), ("(", ")"), ("[", "]")):
        if text.count(opener) != text.count(closer):
            return False, f"unbalanced {opener}{closer} ({text.count(opener)} vs {text.count(closer)})"
    return True, "bracket balance (node not found)"


def changed_lines(before: str, after: str) -> int:
    import difflib

    diff = difflib.unified_diff(before.splitlines(), after.splitlines(), lineterm="", n=0)
    return sum(1 for line in diff if line[:1] in "+-" and line[:3] not in ("+++", "---"))


def tree_entries(root: Path) -> dict[Path, int | None]:
    """Collect directory names and regular-file modes without following links."""
    if root.is_symlink() or not root.is_dir():
        raise Refused(f"expected a real directory: {root}")
    entries = {}
    pending = [root]
    while pending:
        for item in sorted(pending.pop().iterdir()):
            mode = item.lstat().st_mode
            relative = item.relative_to(root)
            if S_ISDIR(mode):
                entries[relative] = None
                pending.append(item)
            elif S_ISREG(mode):
                entries[relative] = S_IMODE(mode)
            else:
                raise Refused(f"unsupported path in mod: {item}")
    return entries


# A tree records directory entries as None and file entries as (mode, bytes).
Tree = dict[Path, tuple[int, bytes] | None]


def contents(tree: Tree) -> dict[Path, bytes | None]:
    """Permission bits are not portable (a Windows drive in WSL reports none), so compare bytes."""
    return {path: None if value is None else value[1] for path, value in tree.items()}


def read_tree(root: Path, entries: dict[Path, int | None]) -> Tree:
    return {path: None if mode is None else (mode, (root / path).read_bytes())
            for path, mode in entries.items()}


# BEGIN GENERATED REFRESH BUNDLE
# Generated by tools/sync-refresh-bundle.py; edit the original files.
# Herdr App v0.1.16 references (Apache-2.0):
# https://github.com/herdrdev/herdr-app/tree/034f8b85f7e6bb71f8ff55cb4a80c548b2578c0f/defaults/mods
#                                  Apache License
#                            Version 2.0, January 2004
#                         http://www.apache.org/licenses/
#
#    TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION
#
#    1. Definitions.
#
#       "License" shall mean the terms and conditions for use, reproduction,
#       and distribution as defined by Sections 1 through 9 of this document.
#
#       "Licensor" shall mean the copyright owner or entity authorized by
#       the copyright owner that is granting the License.
#
#       "Legal Entity" shall mean the union of the acting entity and all
#       other entities that control, are controlled by, or are under common
#       control with that entity. For the purposes of this definition,
#       "control" means (i) the power, direct or indirect, to cause the
#       direction or management of such entity, whether by contract or
#       otherwise, or (ii) ownership of fifty percent (50%) or more of the
#       outstanding shares, or (iii) beneficial ownership of such entity.
#
#       "You" (or "Your") shall mean an individual or Legal Entity
#       exercising permissions granted by this License.
#
#       "Source" form shall mean the preferred form for making modifications,
#       including but not limited to software source code, documentation
#       source, and configuration files.
#
#       "Object" form shall mean any form resulting from mechanical
#       transformation or translation of a Source form, including but
#       not limited to compiled object code, generated documentation,
#       and conversions to other media types.
#
#       "Work" shall mean the work of authorship, whether in Source or
#       Object form, made available under the License, as indicated by a
#       copyright notice that is included in or attached to the work
#       (an example is provided in the Appendix below).
#
#       "Derivative Works" shall mean any work, whether in Source or Object
#       form, that is based on (or derived from) the Work and for which the
#       editorial revisions, annotations, elaborations, or other modifications
#       represent, as a whole, an original work of authorship. For the purposes
#       of this License, Derivative Works shall not include works that remain
#       separable from, or merely link (or bind by name) to the interfaces of,
#       the Work and Derivative Works thereof.
#
#       "Contribution" shall mean any work of authorship, including
#       the original version of the Work and any modifications or additions
#       to that Work or Derivative Works thereof, that is intentionally
#       submitted to Licensor for inclusion in the Work by the copyright owner
#       or by an individual or Legal Entity authorized to submit on behalf of
#       the copyright owner. For the purposes of this definition, "submitted"
#       means any form of electronic, verbal, or written communication sent
#       to the Licensor or its representatives, including but not limited to
#       communication on electronic mailing lists, source code control systems,
#       and issue tracking systems that are managed by, or on behalf of, the
#       Licensor for the purpose of discussing and improving the Work, but
#       excluding communication that is conspicuously marked or otherwise
#       designated in writing by the copyright owner as "Not a Contribution."
#
#       "Contributor" shall mean Licensor and any individual or Legal Entity
#       on behalf of whom a Contribution has been received by Licensor and
#       subsequently incorporated within the Work.
#
#    2. Grant of Copyright License. Subject to the terms and conditions of
#       this License, each Contributor hereby grants to You a perpetual,
#       worldwide, non-exclusive, no-charge, royalty-free, irrevocable
#       copyright license to reproduce, prepare Derivative Works of,
#       publicly display, publicly perform, sublicense, and distribute the
#       Work and such Derivative Works in Source or Object form.
#
#    3. Grant of Patent License. Subject to the terms and conditions of
#       this License, each Contributor hereby grants to You a perpetual,
#       worldwide, non-exclusive, no-charge, royalty-free, irrevocable
#       (except as stated in this section) patent license to make, have made,
#       use, offer to sell, sell, import, and otherwise transfer the Work,
#       where such license applies only to those patent claims licensable
#       by such Contributor that are necessarily infringed by their
#       Contribution(s) alone or by combination of their Contribution(s)
#       with the Work to which such Contribution(s) was submitted. If You
#       institute patent litigation against any entity (including a
#       cross-claim or counterclaim in a lawsuit) alleging that the Work
#       or a Contribution incorporated within the Work constitutes direct
#       or contributory patent infringement, then any patent licenses
#       granted to You under this License for that Work shall terminate
#       as of the date such litigation is filed.
#
#    4. Redistribution. You may reproduce and distribute copies of the
#       Work or Derivative Works thereof in any medium, with or without
#       modifications, and in Source or Object form, provided that You
#       meet the following conditions:
#
#       (a) You must give any other recipients of the Work or
#           Derivative Works a copy of this License; and
#
#       (b) You must cause any modified files to carry prominent notices
#           stating that You changed the files; and
#
#       (c) You must retain, in the Source form of any Derivative Works
#           that You distribute, all copyright, patent, trademark, and
#           attribution notices from the Source form of the Work,
#           excluding those notices that do not pertain to any part of
#           the Derivative Works; and
#
#       (d) If the Work includes a "NOTICE" text file as part of its
#           distribution, then any Derivative Works that You distribute must
#           include a readable copy of the attribution notices contained
#           within such NOTICE file, excluding those notices that do not
#           pertain to any part of the Derivative Works, in at least one
#           of the following places: within a NOTICE text file distributed
#           as part of the Derivative Works; within the Source form or
#           documentation, if provided along with the Derivative Works; or,
#           within a display generated by the Derivative Works, if and
#           wherever such third-party notices normally appear. The contents
#           of the NOTICE file are for informational purposes only and
#           do not modify the License. You may add Your own attribution
#           notices within Derivative Works that You distribute, alongside
#           or as an addendum to the NOTICE text from the Work, provided
#           that such additional attribution notices cannot be construed
#           as modifying the License.
#
#       You may add Your own copyright statement to Your modifications and
#       may provide additional or different license terms and conditions
#       for use, reproduction, or distribution of Your modifications, or
#       for any such Derivative Works as a whole, provided Your use,
#       reproduction, and distribution of the Work otherwise complies with
#       the conditions stated in this License.
#
#    5. Submission of Contributions. Unless You explicitly state otherwise,
#       any Contribution intentionally submitted for inclusion in the Work
#       by You to the Licensor shall be under the terms and conditions of
#       this License, without any additional terms or conditions.
#       Notwithstanding the above, nothing herein shall supersede or modify
#       the terms of any separate license agreement you may have executed
#       with Licensor regarding such Contributions.
#
#    6. Trademarks. This License does not grant permission to use the trade
#       names, trademarks, service marks, or product names of the Licensor,
#       except as required for reasonable and customary use in describing the
#       origin of the Work and reproducing the content of the NOTICE file.
#
#    7. Disclaimer of Warranty. Unless required by applicable law or
#       agreed to in writing, Licensor provides the Work (and each
#       Contributor provides its Contributions) on an "AS IS" BASIS,
#       WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or
#       implied, including, without limitation, any warranties or conditions
#       of TITLE, NON-INFRINGEMENT, MERCHANTABILITY, or FITNESS FOR A
#       PARTICULAR PURPOSE. You are solely responsible for determining the
#       appropriateness of using or redistributing the Work and assume any
#       risks associated with Your exercise of permissions under this License.
#
#    8. Limitation of Liability. In no event and under no legal theory,
#       whether in tort (including negligence), contract, or otherwise,
#       unless required by applicable law (such as deliberate and grossly
#       negligent acts) or agreed to in writing, shall any Contributor be
#       liable to You for damages, including any direct, indirect, special,
#       incidental, or consequential damages of any character arising as a
#       result of this License or out of the use or inability to use the
#       Work (including but not limited to damages for loss of goodwill,
#       work stoppage, computer failure or malfunction, or any and all
#       other commercial damages or losses), even if such Contributor
#       has been advised of the possibility of such damages.
#
#    9. Accepting Warranty or Additional Liability. While redistributing
#       the Work or Derivative Works thereof, You may choose to offer,
#       and charge a fee for, acceptance of support, warranty, indemnity,
#       or other liability obligations and/or rights consistent with this
#       License. However, in accepting such obligations, You may act only
#       on Your own behalf and on Your sole responsibility, not on behalf
#       of any other Contributor, and only if You agree to indemnify,
#       defend, and hold each Contributor harmless for any liability
#       incurred by, or claims asserted against, such Contributor by reason
#       of your accepting any such warranty or additional liability.
#
#    END OF TERMS AND CONDITIONS
#
#    APPENDIX: How to apply the Apache License to your work.
#
#       To apply the Apache License to your work, attach the following
#       boilerplate notice, with the fields enclosed by brackets "[]"
#       replaced with your own identifying information. (Don't include
#       the brackets!)  The text should be enclosed in the appropriate
#       comment syntax for the file format. We also recommend that a
#       file or class name and description of purpose be included on the
#       same "printed page" as the copyright notice for easier
#       identification within third-party archives.
#
#    Copyright [yyyy] [name of copyright owner]
#
#    Licensed under the Apache License, Version 2.0 (the "License");
#    you may not use this file except in compliance with the License.
#    You may obtain a copy of the License at
#
#        http://www.apache.org/licenses/LICENSE-2.0
#
#    Unless required by applicable law or agreed to in writing, software
#    distributed under the License is distributed on an "AS IS" BASIS,
#    WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#    See the License for the specific language governing permissions and
#    limitations under the License.
EMBEDDED_RESOURCES = {
    'agents.js': (
        b"eNrFXM1y40aSvvdTlBgdNrCmIEoty21yNNpee2bC4592WPZOxLJpCSSLJIYggAHApjQy57DXvc7Rhz3tS+xtH8VPsl9mVQFVAKiWPd5YR7glFOon"
        b"Kyt/vsxK6OREvFrKpCxElIhlnm4zORdpLrI8SvOovBdvI7krRiILc+5VhmspypWMcrFJi1Jscxotiu30OKTf3i9EFoczGTx7Fm2yNC/Fg/hXTNEX"
        b"8+htX0Qb9OqL4u1S7MUiTzeit8y20fE6KnujesTbm0Us7/pixT/drtOwkHZfXrboi1LmmygJY/yahYnEj0U62xZyjuUyUISGfJv0ifgNkbDCjuid"
        b"LK/rX5kXr/O5zPsizWTy+q3M4/C+L2ZxWsjqKcvTDPPtomSeYmtoS7dlReZK5vMcJD5bbJNZGaWJWKCjl6RzrBvNffHwTIhoIbjlKojm4vLykl/k"
        b"stzmiaD2EfoscBDeLE3A59kqinEwC6HG8CNORFxdifFEzSiE6rpItwmmVItyR151xF1oWe5QLcZP9HKP/w0B2zgePds/e3ZyIr5dSVFEczkNcxxu"
        b"HkaxWKayENN7EUEgdtG8XPVBVilCsYjD5VDM83C5jJIlv5fzpRRJmOfpDjJWijJNg2eKUNUKSj1fXP4WdBHBipee3xc9vWrPvwqK6K/YdXZH+/0s"
        b"QUeIpi9+I04vBiNFZUoHq8jzwPFNOHt9TcRJIZN0u1wxM6lLmYeLRTQTcbRclQXWQfs0nK1BGb/nDRGlq3Ae1EdYpstlLK8VSZ7iuNqGGqD5/Tj5"
        b"I33wR2rrnu/X8ueZAQFP2OurifncsMEv0zkxMyqhn1OJzch6wztSQZyHoqQoozjGSYZz7kFnEmCOjoVmaRyHGVQEi9Uk0YLQFK+n9hLkkshHlweI"
        b"0bDeF9TgbijMMHElvKJzIz4d2tnFS18MtcZ4YAmsRIldbFj2eziutOhhjo8u0Ov8XOx9I3+fkq6J3SqEgCVK20W2hWRpLpCQlVEZyyEEsCjDcluI"
        b"ZXyfrehgiyxKEpljpGJGIWHIwjLNaeZwAZtBJ+31fvrxv4T4U5qvIbbYWO+n//wPcQzRjxJuwXHSDJ9A9+6gBNNYtYveWByJieiJE/o14F83Yb4O"
        b"aPrrkghXZJMtoQHTHJImSyLtL9u0JDuUgmymHwSiM3aQs1rhJNNEgrbxTk4nIk6hUuDlWsqMFMko0SyWmB86VCglKojbvZ6PY2ND7J18P/7+Tfbw"
        b"xR7/fEX/fF3wv9F+8sHJtt/o+2YsxkfBRLyZiBP1rsyjjefb1gwrzr8mE+uFcWxrAr0oQEsid+LLMPP8hhHLyIBVY7QqZIGx3D5NU0bJVo4sczbb"
        b"5uR6MC1PHyxl6WFMONUWDZz+fZSjI4tGX8i4gNBzi3YAlWtwXppGcnxsF8JpUFNlVv3hh/ohgNlf5uHmKlBS+N57ApQ0Gp0BhgD0zMyDj//0Vgqz"
        b"FaiS3zDB3IN1oDZBJCUed3fYThQQe65qWpJww0zU5xK9lejAouKhG09kDItq9cUu3cLDFDjuDBKZheUKkk5UkNz+jST2ZAimEeeIWyyxWkpj5Qoc"
        b"5VtCeIOaxJBNJGTxbyeTH74fvzr+t/D4r5PhmzcnAc3pVWQ9Lr4YbYTWr/dXyjgmKi/VTsFt/nkEy8LzmpPG1HgM5/CcBdTF7sc8RMMRU0q/0Ksg"
        b"Smbxdg5J7/1zrxoQlOkX6U7mnwCJgHE03Ob9Wt6P6nOk8+LjYEPHy0BEjkzrnGc1G7hSBA2FeU0CoPb4zauvPscGH2B8UpgQGOJzYCoweShewFUo"
        b"0zUUZ+TryRaeiv2IrNCrGpvxcRFQCRkhiahI3i9J/BWE8vwhH2Me7mg+oAYJ056Dx1vSyqUIC5pQrx+IzwjsJRKYSNMBS4pTS8l8wZfSVAo19ivz"
        b"q54xjAZgfW6EtSiMNVtH82slRTi6NeQ8KkriESxbLe8FHzS9YGOwrk8UB7wOlBhaR1AoH8O7IR/T01vogdH6HdHDr4h53A7OjzRR16+/+fYaa44x"
        b"pfaBBh73CPxNZYymr+umCOPQMqNlemLfr8dphG0N+4PG3HDfDFPr4XC/Mi94/MSQUoC7rxcVZGLKAgYe2v4XBk4aX6zONqCB0BniEA8aD6o5r3/3"
        b"ybefvf6Khesc634lJaw4XD9IeYHnT4k3fXGGX2sPeYqnz5hX+8Y8N9ffvvr2u+tqOsNsNdm8nkzLLM9QG7n5Fv4Zv3ibwrZxwAlwKeUqWMRpmuMl"
        b"XO7FAP/5BlNtCA5WqLb3m9NNz351Maje3T5/2Ow3t7X9WDUm57l9S4JWmODsHPKBoav96hYCgt+sISsMOTv39/NbGzabiIgOVMUGJO9hllGUpMwF"
        b"abqCLmDMMQAZFK5CL9DTaAYCpIVDaS4vA24AJkNYQgPqgOIoQziBDr4L5Kt9wNlEsANXFIDB83BXBqce/eMHFG3dJKDEg9+Xd+UNz+/pVYYqfKsG"
        b"7vSoVXs0c0HecYg2l4twGxNSCYvCRJuYXCYQM4oNFfmA9N6NDqxmdzZE4EbCjCTEX8pka7anAEC5igo413gu5xp7XMMq1Ojgd+FsVR0FaGCMVUo2"
        b"SrsVYqiIwqswWWI8SV0fGCuDkZzlKeiFYWFEprBBmd9DrHlFM+RS/PH69VcBTBu8AWQ9jAH8EAFJMk6flXLj9XRXhYR7D/ueP0KwOAtLENaa7WE/"
        b"YhygT9R5C89R3mcSKMppJg/US6d/lrOyR31e5Xl4H0QF//TsrrAA7eWaOwNWJaf/dZQUT9kdIHahtzaedGzNnW48cbbXQarV35DbmqLBH+t9EMtk"
        b"ibBJOMTmcpO+lTa9luxsoiXZnGr+hgjN7qA1G5kH5OruvRdkdfqAtHdscPEWsW+0uNeRE+SepQ5ubEPwX4n7bpUCeCq507wPBBlWlkJyOsrNwscK"
        b"9qWwKhxhUPigJqSgt1jhzJQvJ/k3fjQhd4s5lKM1Q5V7L40dQl+eMLnHphMOCUuKRjxypRTA74zOxQhQ5lFe3lNQGwIxKz5YQD4kIE/jzBDbNYfa"
        b"Ax/wrKHloM0p2jI5Do0/n0DjlS9rRgZCHBjBXgcGJCyHtCOxN/3NfsrczGEJIb90jQoY/gdzPDAtQ+Yj7Rjxi8YucpNhypzSCDqUDFX0FljRi8Ip"
        b"llBRQ7BBcOSFLD8V7b7fYvMYCGg2IV6/ZuUOcIx5BDTaUGnehEZEq7Dw1gwqaf/HYhZAhH4rXgzEP4mXF+cD9pmwyThk6XJxrdXKUZyiacP6yiBQ"
        b"nJAsSexdWmwV+ByhKohfANoC+pFuEZCMdfqwQuWK7YUSXgpvhSSLrXVajdGhCsX7crai9BOfB2EoFUEvwigGn3dAYBKSLln2ZQ6Ezj1xhEQBnYzS"
        b"dkm67lmxaMdxUQiLHsBXMYj1vJIPrAyUGrN0E1xHsMLnqV6PS3OgfVFOzKHqKEhv6bJl1ao1KiirEW89uOKXA35Nf1ubjuqAWvv9Wuq1vukOAXOw"
        b"uArGKmkZcLpk3pvU2cFa/22D65hMlrlKiiuyu6wr8aZFs043VUSBCM42mQbYDMNRRd+QN8Q5IjV+r3+2tru30p6a3dpB8PkddB4tfOF6IP10aG7/"
        b"gA6x52kpkB5rRIVTFE9wXqxlBQJUSZZEMd3s/5A5hSmAmx5Uw/MwWbdGU6Q5NlZ64g4wCMwrXb1JKQWlghNAx2g+sidU2XzP14cU7G4WgKX1c+Z9"
        b"WP0+XXplkKUZNpxXjQxFGaaengUvq2bObXvz6C2WzO68l/i39M7x79S78O1Bpw6aLYN5tPH16N41QVTlpREfOVMjVvVUhMX6rZRy5W4GfaO5d0tb"
        b"P37+QNHX/tZ6t/JenFqPTGX9uMS0H1vPOaXiEbR9ZM+OYy9uZqAP5sFqdzZEidAlj7bXJh56noyZbhkr3nKrb3VLk5tZHAEHeI7Rof+slLEdRvY5"
        b"yrTUVzjXIwavB6l6tjrurXUV/ykQud2k8+KEwkGOgI9nK4RK8oTZCfHaB+h0q+OU0/ODUQrc6paSBa01lITwqFPPHHyhbJ/dm4IBrwqg0wQgr2Ze"
        b"TW6vm9zZSs7WRGrvKaRaJ0b/VQqWSblmA1kppWsa8brDNmo7ZxzvF5REqtI+BQGIW+p224fjz2D7OAPaV36Wc3jqYkQSxEkk3wUiXAVmxMioVFBR"
        b"SnKGfV6vz4lBhuKuHVhHnAC2veaaObgOVO6HWcskA6Gs267UMRw0G1gYluSJKR0UdfhFjuguRcSz8Aht4I/F6cj1C+PqrMHAoeD8ErY7FOMgCGhH"
        b"fTUb0OpPf/87gVX8/LE3USkcLSVBwOa1Zsi6dvjtefQk/w6XauaY2K5JWdXt9Jt05+FECrqYTHcJRfYbSFfDzK7JygaljSl481XajJjE5OnEmYM+"
        b"ohnxifIHa5Ot7IvTc4ywxXHUNOvV/nReCeQ5p9SwiMoeQvieP1Qja5sYZLH34uP6Ka8NYmX+6paVd3ZRPVi69MwyoIN64S5T6TqP2tGwsjd0nA1k"
        b"HkaFZUWMGTXptQ4j2jShnnUCCo9bGUql0JR/VRcCDW2umb2nhIvGHrAJ9RwdXopWgyCzn4qJBGXyChkvbjgkwcOm9I7PKWnzMWVsTj9CS+65Jqph"
        b"Cv8lTdWNgU8XJ4ZHKd2O38TeKZhpnoxVi5JsW7ZMaqwUnFXqhx9E9fhjrz3vVM2rReFmGsOVWzt26IJA25TZxn5DcqVbqJvfCRoqlwDAmMxgiVwr"
        b"Dem/cnSDDkQ7GT3PWqX2sas1Rm7oUlM/OVcxqqk6QJcWPmOFtsgEPOh7lCGp9r42BI6F142UNzziiFFnWSmhhRgpFCtYIYpIY7oHvhdFeF/YmV2+"
        b"EK6WDKtVTMTvmh2VlgRcdmEhA6kaA7txv8nuVpHEI65T39I6zvMMh3jnnT7iQvUKGIDh3sc6FdxFS5Xvh8+p7KomS2tKl8M29gjNrPWGxx+I3tlF"
        b"z0GYAxLaBTzmzRShZpNSPVDNTvjYMVTBn7cFJZDqBg1Nj3rv3FFjGzb1wJoXrOkv6518+HN2UshN9At2o4mvZa3OxH42V6luinxG+tIoxM8yOLBN"
        b"zhl1HdVHLB0vDp8XW5NuGzVXl4wqDHA82c9ZYOl157mUrgzV9MTgwcCK12Csia46v61je04JyI307Hj1UNpbeQUrFBu5uqpqOiiJoWszHLxA8U4d"
        b"q42qjB8nty6ru0Ar9m0lRZo5rDrG7FfpvUbqA0iJ9mhqtLx2/rXOyDjkEtwgq6Quz4kdTKHdJ+Eiok8xRZDU29Uozc1wVqL4SiX567tRj7J6jIXV"
        b"7ahPKT7rbpQKl4aVeWWsTLQVZsIIK0SlWErg7SQVVNjE4Bnom+DcNonJqUdcIMdJDDtLCN/tZgnrU6T6LogTs7yCwortDRxaZxLteBU9LOSgj1sd"
        b"tZrTJJ50NlIRx3fUiiqV3WlmKbXchtNPKG3dKvo4lC2uBnDtQ6hqH7y6dWla+T5h4EOBTp0Vp/fmnlULsQnX6itZuzuXJ87unyi7fKG3Ce+US9bJ"
        b"kX4H5O9mNSdOaiiOAS4YV7kU32+oBq2j7nQVRZpmzQs3WUZ2oWaBb06S4w78OmGr4Hl3fXHPc6m5PTwcm99heugaiU0IZ4/4pfWsOtzjhP6CF3f0"
        b"sxFHsIQ8Kj/uBuUhcTtq9Le2o9qZ+TReB01OiebjuXSLAFLrz1Vk6oXdUSQMAb1u6d3Bgx85wwkdkaml2fs8md+631BXlE11qmLTfNKMVnPePU1m"
        b"S5k6qY6I0ZIL38SYmg36PpooELOVfIvYfiQUPVwQqy+fYOL0lbIqSKA3dpWvLumpC03juWYp77iDq2wZmjt4REUabC3TjMbDMICiLWTTQ8SqC908"
        b"VjedoPQFWrhhYxquRIHz20B/6RK8MTHV42Hmo8MH0zgMhgZuzo+GIcgN20EuR66nL93E34tG4s9+bqUUDyT9agDSSASaPGdnfpA3qwEPWOKVY/C1"
        b"RvBOwmybw4LcZGnUXPpwGHw4sdWVZLyR6nq/kWqcwc6AKi4ACJeqAsTJMJpNWAfGdwl1aD10Xqobro4D1auZS9tfmJzUWoTz14QBAO4SzvbwjWDP"
        b"zVq6cUwzQD6iOTqyjdd8R+Cx/uibBaMhlma/YrCRc+1lj4kUb7aDwfQjMZdlGMU9dXmpHgjVhOSG4Tw3kjAPV6EJVRxtpjTVEoS9uCqvrwu9qAJ3"
        b"W6YbHNCMZ0m2mynaNbwpd4x8ClVMaGZLMXO+iwpZFyUXWDQw778xrVyVViQwwKuUrM0M8QFfuotVyn4E/WZpFunrv90qjfWlLF+B//HauXnVxah1"
        b"tSp/FuC1EIwNXtSXAhxJKahVaAyFbsrX06b5mi+cwgr0aYKGP1d3al2QI+y41aPpmAoL+7i2ahMm96pPGyT9tp3jtPAMTX6ly0Z5livxwGiGUBef"
        b"+1CF+2Kvag77QncLCXJW5bZqMdIw+pWrNIEQwnaOo9erPE8HT2qIo1jUiXBUfy2sh3hob/Lk+zfzD57rMlKeGIuQ+SezT9vQTY1TKiR7AFP+cqC4"
        b"wcq73pKpZ/m4oe3uSccGg+cPitTGXlQV6/52xOuM1xOu0Na/VsjWVMI8XllBAKJ7EcBe3uR776llukm8nZCY+JqnGnhX7Ks4ZqoibOCmvs6oQY3O"
        b"+Lek2Eoth1Zq+aIztVzJNd3mX4rOrZmeZN5M0X+KXxK2JfR1x4qKCrzbt1lxUn5066sM124VzVZBQ3tU18sau1lVvSdUuGS9KbI4Krl5PCD4Z+rn"
        b"zDlU+NC+5u7Og1c4IVweQgmNDHfHFWFn2vsxiKDBxbm7yDtT2F1p7K5ENT1SCQ9b6r07vDOzinD/ZucNfDg6UKxlM93lFCgq4MDusvsmz3WDEQeD"
        b"XWsazge7Vg7vaam2RgoWAk8lBL7fKjDQ8cSKbYcVM4UN2eYkU7MUSlVAUW15aD4GaIwqvjaxlQmMRg09o3U7sCheHISinQn+zDt7Cq60b8z/71Ei"
        b"4o+4jDKv4gOM6HcJlYMQrvqaPtRQ32gBKfZ+VXT5zgKUoFWCclRRuXem0rEW2U4q2wDc2oX3qvqXmKw+QtOsUzVPSSqYR8dUmz8DLCsCaz6WMn6v"
        b"MkSWRfp1oOzzB5vfJEnpYsEcJz64OPaFb5vm73g/oSpcN1cODO+4gT8TNN8cwD5z1vcQgmT7TeZd1ybqJf5UfbLgLBJOwRBKkaqA15yKr76JA+vJ"
        b"/xXqq5SMP0e11YjKT8BKK5cE7GKY4Gqc+nJDjSBHUXtXvsrSzpMCTfJm8OzeQTzSgZes8Q0/fNirvMOnNGtMVt6LwbuMQevi9ZEQtFmzwgFMZc/a"
        b"16kF4rBZsyzjF9gPV911P7q/7VB38tRUBN9QnYpftv5wuVWVo6k6X1rd/X9YB/8Rz/rkO08lFziw48cyE1WdSx1UAh4OrDnfaU2fYE+dqvxGZqUR"
        b"xbcC9UYg70b5oyYdbcZz8NF199vGC22YQuL9of8IunJumc2oTXiHXxYaiytTIE7PBtjK2WBw6H5Z3USZK2W+M7L8ol6JTIXfPj6zlpELWvOQYLR3"
        b"2U2PUxh3q3MIzx9oakiQf1AmNcQ+tLx9uXh4PTNJuyDroKCqgSQmVQqyNfqwVrcmggt5fPiRPdxmPnV9lPn29fU7SxKrL6BUATdP3iHEbcxq+TMC"
        b"mcahdaSM+KMzvt7i7AlfkA71n0kQnv5IzXf+DkQh+fujIjBf8NCnvGY+5ZvDnD7mu6O0rSotU8GadYnGnzsnEoh/msIHIDhb020aL2jnbpaKvktz"
        b"VaaP/0qMzfd3qk7Z+vrONJjiCbLRfbGRBC7wqC8t9hTUme9HmmE33TM0P2jgxL66OAn5XoSSzHyH3AT8LqC4ErfgGIxwvuevxYrsuArO97d2SKn2"
        b"GoSld3zqO38NwnkT6K0E2bZYWfEG+y/dk18Rhyq+OBTpD/TG+UR9huFAmZ7Fu65R+rM+NbjB3HE4qUDw3spLMlnvFxq0jeh+lLRVZe/UoYvf61uI"
        b"qFQQcEW4mZJQ5ptR58+MULmgLSgaDl6CjR1piUNZ/qVdvmrfNCwrLlv3DaF93+DWRXdeO1RBX8ftw2Ogjqk6iOOy8mfDOvJlF08tJW7fIHARyEbO"
        b"o+3G+yXg7de4FjiQ9WdWdSf8l63S5KcFSNpXdTvG8bJV92Ss9fJAHbEbXBzK8FsessMT6MRHLZXVJcA7apzfecHQwhNHrvMgddA/jqrURQf9B2vX"
        b"aOS+SqO0AdTjhdR8tcKJIacm7LFqML7Iqj2dk8R0bnY1LVduSYW5IjakDo1NrWoulIEZK4uDJ76c9TpNi7k8rg+utYw/MVfUBz6SoB03vpMg+Lay"
        b"6l05OlJMq9tUsVPpnTabqvItfuwqj33hllkeVSyrDv5ZHTXpc7ROtiP/qczY6UWjbeWdnza7lZS6a7RN6w9DHk2GPpYOxTuT9JvKciexscbrA1j1"
        b"tCqEMzbw8EckrxrfjzgzO22ikb2zHUAPUb36Tr/9uttGPyFZ98ut86Ho1fq7WAAb0GHAL/0BTV+so4TxWZptM/MnjDgI6sNXk0IPxen5QP8FrSEZ"
        b"DF3GZr7pamSVG5nBW+tznSFiE64AYgPsxrg/4xsTriHq+MzE7zvzWY/Vr66+sD2xPi4bMAp/ihJVnzBR1atdr/6IyH2V6msRDTbuZVlBcyoIEdtM"
        b"cLEaJ6sBpO71H+fQn1+qYYF4HROAwnEWhO4ZdYXmD8LR33ES5WZ7B0R2T8m5oOe3N68IMvbLCDJxo9eIPcl40TbtKhuKkV+qb4UWcbq7ub8pZjne"
        b"81/ZCnBqEtPFO0DDnl8XvJNRb1SF/yrWauWdvfwFlqX77c9Vf7ODd+j/i/83/Xf+BtpBdev9z3/3nqI8qih2/+x/AcyWYHY="
    ),
    'tabs.js': (
        b"eNqdWVtzI8UVfvevaE9twQwrjy+wC0gIZyGVghRht2pJHvAabWumJTUeTU9mWpaMEc95zkPe89fyS/Kd0z03Sd41FMVa6j59+tzPd1p6WZjSinvx"
        b"D63WA5Hq24GobucDoZdyrsRWzEqzFMG8WOmTG22D0ZGuTywms0xtBuJ1Upos+0bmabZzYCor1T1RFTJR1UAUMqc/5SofCFOo/OWtKjN5NxB2oZZq"
        b"INY6Tw2kqRayVOlAYM+sLL4ra3U+r5pbFqpMS9xwNFvlidUmFzMcDXOTgotOI3F/JISeCV65jHUqxuMxb5TKrspc0PoINDNTijAxeWVFstBZKsxM"
        b"uDP8tVS5uLwUV9eOoxCOdGZWOVi6S5mQbx0xCV3LBM1l/I02t/i/FmCVZaOj7dHR6al4LZdKyIqsIGD83FZiadKhSEtTVEKKykq7qsQ8uysWA3Gj"
        b"FK9mSqYwipiWMrlRVkCTf66MVfGR1wcEOYQMq0iMv8Qf0iQIorhURQZ/hKc/Xf30prj/bot/vqd/XlX8r95ePz1dDXZo31yJq+P4Wry5Fqduz5Z6"
        b"GUJpUuGFsHIqviG3iBzqpCJc5fxhQILJmVWl0FCsKM28lMsIRskys654kZX+sBKZvlXEzWqbwZF9k2QaSqVGVSMoT6x5s1BlBffP5a0iO91VcRsT"
        b"mZyqLIRgAzaW86EzDokB29DyZexluoyJ66ihoSgGDc7HTqXL5rMYOg5k0R9UudS5zIKRj7njHa4sfxMMxLW9gzTGHeyrkM7FrDuHEgzh1iOxNivE"
        b"ZgWLF1C+kHZB1vIB8BtZ+HQorAJDsgmzQDLZhTB5dscm7saQmJscYdLYAuwgA8Lht9PrX3+6enHyozz55Xr45s1pTDzDjmDvjiGcryMnanW0KstI"
        b"zrHT9oMP3N/jsbM/7nAG7O2webFwzNLRB9qKdZ5kq1RVYfCnIKoPxNZ8Z9aq/BqmhbEaxt4D8Y26G7WZFzZOHNf3/PqrOG7czGxrmS+dREPvNuSr"
        b"2nBRS9VMrjLKMllV4gc5rYTaWJWnFVdUV4BybcO6ctiFriCRqipFpcPlf7NRcS3Fereoxrlah76q2PIOhdQxQRXNKtD+9fXL7/GthNaZSWT22poS"
        b"wRbPlf3WqmUYOEoYirx2vw2iESpoIm2y2ON1vx1xefIh3N2EdexdoVAZu6tk5cBMf1aJDYjkRVnKu1hX/DfsUEbR/lUdxde6oAy4FzJJhuIMxd6i"
        b"vvEnafkPLEwfxNaVUJcZL3PFJQf5L9YLpTKUbegVUyUyq2RRyJTSoloaYxcnzrzk0KVZIasrdtRS5neOW7WUsL665UJDLOeI+1WphlR9F+RvJyc4"
        b"InU8V/iR7xShnKJNOU4Xz0SxiYgcO6picq5AKNgmn4O14+Sq+NyQTLLR5PkZTpPijtnSIH2IAySD/8/PzsQSqWyEkrgWgq0rSmPWP1R1pJEDVZyq"
        b"zMoJdFZVvXFgK76LqB3vLoovYW/EDCUFYvY2QAbwlxxBHviQrDPKfdt2+iN5ufXuAGZaY+XPEs0JH+uQhoKvFkgrGAntIReyLCnXuGRJaoG32Aol"
        b"3JS8fN161ZeANBpyKYQ7a27UaATnOKpdSX1FIINqX8Yd4zCzSbHgCk+BzAdUypFM0p6IKpYWZrh4dkZr3j6wzEe0kyTiC3EWiZcc/zFKgJ7nIaDN"
        b"fhiLrVeXGY6Je/MdbJ6OW96jjglzxWUCJiQ+8AVCYyguzlqM8TcUxhh1J2RGEQTiMx0FKHGwjLCJeq5yN5+MBbNwojseHzGPmoqvfvq0/srsOgp0"
        b"4uZREVOn7g9oUZVOFcPBTOgKwi3VcqqA+TgLGC4OfQ5RgnCkI6JgQN5D80sWRifKMQyTzFBVhVU0WQ7JIhaU/7mKkEyAagQ2iREihGjpIyhLlZgy"
        b"JQhCsVHd5ckrkijkOxxazQZialIgVJXLaabSbo4dMx03DybtG9m7kSOft+OFTlPCk1z7qaWAMdABsMot99W2JRB3Zk7IlQqtSyZaaXPZQ1Fdslda"
        b"Cg5oAE4FdFr7UvT2Rc175CszqqFr0K0IXsXQ8af+20qkc9Gr761MTQFAJ+L47dBd1eeva2UB+GVOwnvjtt3dnUffqjkNe6I54fgwWQdG7oogdrW6"
        b"53sGMIrV2bBTh8RTSg7fWXZZgyWHeOCmkLhSGfU6ynFUi+QG8c2KnZAfscxzwNCphJzvn0UA80md1scCJtp2LoaNVO8UAkYdOtU50424tgrXf7d1"
        b"Zfw7ac7YEACELIqmSh0wpBZplspymrEAa5NHPJAJw5ATxkKK5h9aVFOXdG0h7dq532S6O3HXURRKHQd80fNVzB6KdrR6MEa3O4Lshtm4jo0uvwdI"
        b"27LWg1LVDpQaONBFSDyf69kO0GmqHObGVJVhf2p0aYpSVzdAnyvdpKzCKOapsqCZrfDVoU+PWMpr+svYEvTkGbVL5KvK2FEzy28h0obAL3GmynyI"
        b"N8e46zx08MrRXNMI3SlNNVVbmuoVFEN/9d4e399GSf/cuLl6dGifz4LI8e5WKH/bl2Nqxx0o7f9MrJlocmBP2R5WsaagKXmCip9seFRONjGtTjAb"
        b"FHIuaZbsu2y6stbwbK35lWJKfULy0MkMUn0LP+oU2xH66y8qvHgOv2ZqM8nRlEL3mUggWjVJADspWuKfV5VFULULJb0cqDTEaYs+OklMZsrQxqle"
        b"RvECAKnEWI8Lq3g6xzKv7JDOkO1z5hNF3m6xySeMgycpfIxyo2ZU10jniPaSTCc3odfHPYSErGTPCCQ7mSAZCM1a9xsTTWC+9e0GNccgwiOhZoJ6"
        b"UOzNyojn9x1symA70IPD7kzfJ3JTn38XSPyrQB/M+tct5763uPDkyT1dt30Lg4cXn0dxsQnPz6J4Lovw09ZDn+45s+tu9ggHwvlF/FnUlGt+OUGx"
        b"ILmoFLshPTWE+jmaGdPmwPtlpoFqyAAJvherauHeRlz404xAHaNhHGMmyEMtvqhzBggmIyMCh8DDJMokWUgMJGHI35rgv39MFlGKYPahAkhNLGo1"
        b"iqeAVND/PPKffCAmDdAR1u+gqVtEV4n+E1H89khKqSvu+y1JJ6x7pG2EM/lyhYLREeihNOmQHM6HsGuUwzVhd6rXIz9gcApB2BXhG0TshRuzGBE7"
        b"fzeNnbOAscAhiVZFK08vyzoQkJ5Exz1RRg8/N7Slk89xWyY8ijxsFnRHWhrDGlldUyC665hKn6a6PPR4kjpRp9NsSNpN/fbKKUt4awfAtKCHLutg"
        b"rK5pWnjzsNNKPV+wlSaPcFvn8Tm8d4+twVLlK5y/gQKEtkyxKgJ6kk7tggYvjHTEBCPdPaWhm25AgMFxruywI/GgGWBqwLyl/3Y8zAn6lTH8wtfU"
        b"P50w/Gpy1RXf+iHLaoTTJb3TN0t8wPWY8092Sr/LBCQFv+k/cKSbB+42172WcjNZh+efntFD7ypPgNnCuhkk8S/GuBfRt0/uKZq34se3BNLxMdpV"
        b"Mol9XeNJe21KmHge7ClJWgVwRXVKJGy7E5f6p1Wh81yVMUiCWvKLAxW2VtzfAVIcDD/H/PseoaYAfTd+/O/vpGC/L6szEQvyvO0BH3MZs1c1h+tD"
        b"1+6V4y5H6jk8zHa6zn7jf1T7flQeNInHlx4qSXvOob58yuQ77oiiGl11UUJpjOWWSxNNiNCmyX8qy/rXE9ofiMCvBiCggdn9ENR5KHpJs4i8Rcih"
        b"MWQVD/VSpMDoc5We5LIsMVrUrKlDTpV71KOmiT7HzdJx9eitijtSZlQ8qlcy9TPGGgAikxadZenCYCkTUwVUJNfuIZxVoB2KP944XsczFFJ0TIUp"
        b"HwukGvB5KWcznUzcFT4cLt3TC3IMWAI1i0h3KK/OrlEun38SidPm9y9ECCWeOAEGd7petq8K9D7UrJJToMOGkNRZE4VDjLtd57gHmL4n3JgZuXeP"
        b"Q3tu3u1BQT+/89RAv9yFQZPCcfcN+iqY6UzRFBU48FEF19234Ee9wOwp8NUhNM5Fbh+VMp1T2/240HmYwULvScb9ZPgueOjs8eS+gYfPGR5+5tDh"
        b"s36F2oGHLbRvS0QXJnItMTkjnGZMegAOebI/CoTeVVB6/dZXlj0cQmiCzP07Hy+49/+hRxZfnn7nE0uvmu10wQNjjq9ju45n7EyZTk1S52iSZ81Q"
        b"UGRhr5S4QPh4z/ls/Qb6Opw83cPMNVDen9v2UeFBwNcCDgb9Dsv7Xwv4FYDO1L8eNKTOEt1Apxbhf0MJfFCfd7Vf1PbYUdMrT1E2y8x6svEyoERR"
        b"y6Yfrv1K2Bk6+jH3zlFl7wXgj0wvPVhW/+wfuoeTJTSgs9GueVwTcZbJFUVe8LTxxiF4CaKTd0PMZ+gEC0XhMxTPzi9orGouZfCw90zqy+kBwNjW"
        b"xbCtuX+pP3Aj52X+1zXy915Wl+z3XFeT4Z6v2498pd+q/x68F63XN+i9a2qbI+70EoFAttvp067Fo1M7lOyupcHkFDsnONgDLc8JHAf/+9e/G89x"
        b"RXFM4uaaAxi5EUVuHinK21aUJ/fruD5IGJpIT/zDLP9uwrLKTbAlad/uSPuf/x6WtpbkHdI6aOkO/G7j7WM+Fui9yPDj6JC4DnDWoHF7tD36P94t"
        b"g1E="
    ),
    'mods/agents-green/main.js': (
        b"eNrFPct248aV+/6KEqcnAcYURKnldpuKrOn4kem47XasdnISmpZAskjCBAEEAEUpCrOY7WyzzGJW8wuzmF0+JV8y91FVqMKDkjvOSc6JRQD1uHXr"
        b"vu+t6qMj8XIhk7IQUSIWebrJ5EykucjyKM2j8k7cRHJbnIkszKlVGa6kKJcyysU6LUqxybG3KDaTwxB//bQQWRxOZfDkSbTO0rwU9+LXMERfzKKb"
        b"vojW0KovipuF2Il5nq5Fb5FtosNVVPbOqh43V/NY3vbFkv66TSdhIe22NG3RF6XM11ESxvAzCxMJf+bpdFPIGUyXAUTwIt8kfSFv5bSPS1gjIEtY"
        b"F7aQ5WX1kzDyJp/JvC/STCZvbmQeh3d9MY3TQpqnLE8zGHUbJbMUFgjv0k1pgF3KfJbbgL78+O2rX796+9urzz/9bV+EmzJ9GwL2EPZsM4mjYvly"
        b"WkY3gHSAVM5zab8o7pKpfuJuZqLgKFQfDgGiiQy+L2DaJ/NNAq/TRMwBPi9JZ7DcaOaL+ydCRHNBby6CaCbOz8/pQy7LTZ4IfH8GbeZABd40TWCT"
        b"p8soBqqYC+5Dj0AO4uJCjMY8ohDcdJ5uEhiSJ6WGNOsZNcFpqYGZjJ7w4w7+rwHYxPHZk92TJ0dH4u1SiiKayUmYA2XlYRSLRSoLMbkTEVDjNpqV"
        b"yz6AVYpQzONwMRSzPFwsomRB3+VsIUUS5nm6BQIvRZmmwRMGlN8CpJ4vzj8CuBBg3kLP74uemrXnXwRF9AdYdXaL632VQENAtS9+Jo6fD84YyhTp"
        b"icHzAOPrcPrmEoGTQibpZrEkZGKTMg/n82gq4mixLAuYB95PwukKIKPvtCCEdBnOgmoLy3SxiOUlg+QxxnkZ3EHhez/4Z2rjD3jpnu9XZO/pDgEN"
        b"2OvzwLRvsMAv0hkiMypBOEwkLEZWC94i/8N+MCRFGcUx7GQ4oxa4JwGM0TLRNI3jMAP+hMkqkHBCYFOvx2sJgAsAfGhyD2Q0rNYFPHM7FLqbuBBe"
        b"0boQHzft5PkLXwwVo3qAEhBRJaxiTbTfg+1Kix6M8cFzaHV6Kna+pr9PkMXFdhkCgSUsaoBZgbIUFpDIyqiM5RAIsCjDclOIRXyXLXFjiyxKEplD"
        b"T0ZGIUGKhmWa48jhHAQW7rTX+9tf/keI36T5CsgWFtb723//lzgE0o8SegPbiSN8DLx3C0wAkoLei95IHIix6Ikj/BnQz3WYrwIc/rJEwBlsFGHY"
        b"YZIDpYHgANB+v0lLFH8pgE3wA4DQGFaQE1vBTqaJBNhGWzkZizgFlgJcrqTMkJE0E01jCeMDDxXMRAViu9fzYdtIC3hH342++za7f72D/3yJ//mq"
        b"oP9Gu/F7R5t+re23IzE6CMbi27E44m9lHq0935ZmMOPsK5TvXhjHNifghwJgSeRWfBFmnl8TYhkKMNNHsUIWaLXh4zBllGzkmSXOppsc9R4MS8MH"
        b"IHc96BNOlEQDTH8W5dCQSAOUS1wA0dMbpX2MXnI+6peodUkuhJOggkrP+sc/Vg8ByPZFHq4vAqbCn/xEACS1l04HDQC0zPSDD/9TSyn0UoCV/JoI"
        b"phbEA5UIQirxqLmDdoQA0XNRwZKEa0Ki2pfoRkIDIhUPmtFAWrDwW19s0w1omAK2OwOKzMJyCZSOUCDd/gkp9mgISEPMIbaIYhWVxqwKHOZbAPEG"
        b"FYghiUigxT8djf/43ejl4e/Cwz+Mh99+exTgmJ4Baz/5Qm9NtH61vlLGMUJ5zisFbNPfA5AsNK7eaRgaHsMZaM4C2MVuRziEFwcEKf7AT0GUTOPN"
        b"DCi99+890yEo09fpVuYfgxkEiMPuNu5X8u6s2kfcL9oOEnQ0DZDIgX47o1H1Ai4YoKHQn5EAeI1fv/zyc1jgPQifFEQICOJTMOgAyUPxDFQFi66h"
        b"OEFdj7LwWOzOUAq9rAxD2i60j0Iyz0RUJD8tkfzZfvP8IW1jHm5xPLAaJIj2HHC8Qa5ciLDAAdX8gXiFlmYiwRRTcIAkhV1LUXyBLsWh2GTtG/HL"
        b"z9ANO8D89BKkRaGl2SqaXTIVwdatgM6jokQcgWSr6L2gjcYPJAxW1Y7CBq8CJkNrCwrWMbQa1DE9tYQeIFp9Q3joEyKP3gPmzxRQl2++fnsJc45g"
        b"SKUDtW3eQ5tzImN49VX1KoJ+8GaK0/TErl/1U+a91e0XyuAH9U02ctUd1K/MC7f/HwDOwur9O/WsuuC2xoexnJfUbaxXUMCmvJkbS4sWFJC9otRG"
        b"oa1QrcKZJALsCKyGiKVOo4EZ8/JTMKbffEk0eQpzfyklCH+wGACcZ/D8CaK0L07gZ6VYj+HpFaF4Vxvn6vLty7ffXJrh9B7xYLNqMEXqNAKpWQnj"
        b"wMwkhrZg8rNhdCzQLACzjhUmOhtiidgqh5pbiCzVPGIa5iCRK2E724CdAD+8NboxUYICdA6ujfRrlPgFCIxgHqdpDk3BEDgeDAaWbFq7TbDFc/t7"
        b"uU1xXxLeGJC+yQIegixERshLDxi6N+j52nJcg9EL/W0FSsCBEFmLj87FsbHrr5/er3fra1aS1TuYz1v7uyH/KsS/4nC7a619GKhlbV0V0DjjEmA4"
        b"Oa0cCJz/Qo+9NGOv1dj1qYC7oO1yt7y2eBTeWBMuYUKYYTe7tr0Q7d0isbPjhRsdZhl6vCx9UXCyJQhbfQj2LcgvYwyC2IumMJu0thnH8jIww8DE"
        b"BecSO1T+2UEG3hk08F2/yAANujsCsXqBzjQocmpKtr6H//ED9JyvEoDEAzNK3pZXNL6nZhmyK246blWvZbO3xgIiIJaHxVKihb9JYN2RAPdN5okM"
        b"0Q0DazKRIOUl+zoaKwmuPgEJA9QVowEkQdUvQNWgJUmm8Da8G4KNma7QYEWZflcukUVwlCma2asEHbhwgvqDDACtVD1whW+0LJ+m6zVyFWgzWIHi"
        b"8F98+uXb15+i+mf4R4difEFrOIq0FOAvbyU6BKAziRu4H9sHo1LZB31RsnlDP0q5RkeCHxzrpy+CIPDgLYHHbvIYZF4MgHs/T1O0evzg+zQCR0eQ"
        b"NWEDckkYBkjCPhusAE4Fohf6ZOfBFzUyCMq19BTcpVZIJFFDY3Egk1qDlDipIu08Bbs0jGEXCnIgcF/OCKPgMQA+mZKViIti9Ho0yrWNSdxhUTY9"
        b"v0LyDh3y7lcWONK4tV69WEPuSNa9NTieR6wODhe5lMmRTYUBtOk9hugBDRpSULP/8tlng8Gn76OmZW6wuIpYMtS76bImMYK8pXDOTM7DTYweUAi4"
        b"VSE0mFCiNsCAF68xiUrvSsWJpre25KSX6IuilvtCJhu9cJaZwAAFwBzP5Ez5NJdgbfjWRwAENkfOLjcTRlCzHezvp+F0aWQXwEo+XilJ+4C+SnAv"
        b"p8swWcA8oELA11zJDIy0KRAFWGOSPUL2Tcr8DvQjTa67nItfXr75EhRGDtYoKLMwBsczh/nQOHoFDOL1VFP2xHv3O1AnYgcarwTAGqPd785IEygR"
        b"6HwFoi/vMglenPMaLeBeOvleTsHugDYv8zy8C6KC/np2U6Ct5nT1lYGvjE7HV1FSPGZ14OIXammjccvS3OFGY2d5LaBa7TW4jSFq+LG+B7FMFuUS"
        b"XDwb2Fyu0xtpw2uR0TpaoK1hxm8jNR1fvJySt6+xhiAok82ObaJTQsrKji+5wU/6qvzsWxCta5kHJPe9EzBg+uCy3xqz23LGQWzmtG8EFYZEv+LA"
        b"qZzp2KjnAMyRUhVW0iCrYXycOknLaH7nOd8bS9YYdjmUQAereQvyAkFpAG3ANuQGio7cFCe225yvryzl1qVwANsALOqx47bhOgZqBL+tUQlRim3a"
        b"ELVTv3bt2/hs4OyjNUAlml5WprCST+SziGVILhzS7FAji60CgBTNbaWFwKZgMwF0UZxuZkEbIMcuPVUbjD3clam1gIwn8MACXmMIjWXrdolKkmWn"
        b"wksg0MsgSYqOG7uq4KcK8kfRnKG1wSseEAPHSKoqjIiUpH3RBF3WGdoXZL+oruwil9r4hLbsN/CycbklRvQ8dEcxCL7V+iWW0DjKyzvtNjDOrWBY"
        b"iMEw7OfXeAxFQKi82A7vNLSc3Koj4hP6qk7GTwKBrF5pn8rtluXyRjO0wuso1DbL2GZLbAnakh1FCmrRC54XoyC8oU4QT9EZtWEcFlsw2SkYKsst"
        b"2BOt7pgOcyqKDNRYHUCS1wj6HWeBDSyHPJ8L4QU9BEANQ9wpsdMA6n0qcw20pSDooyt2YEG/0GQH5sGQ6AN3EqwnFdcAsxSGzDHFoMLMIUd2Ayuy"
        b"yTEMS+Dji2AdZh4amMArZoGaZS3yGa3AnBkjDb0hxRsAavNIFnV1S4tQ0RJga29FASdc/6GYIjI+Es8G4t/Ei+enKDDAtZxJIF7ponql6MBRakXd"
        b"vuizsi7Ii0WOdmGxWftz2F8Afo6OgkCNKDDIFKu8pnEuGO0FMyXShJBoTSltwH1UGBOdFDldYmqK9gMjJBxdn4cgq0Bk5REsawYNkKdlHhYcKYAt"
        b"RAhwZ1gTS9TDnhWnbtkuDG9DC+1QGMufxRNxG4bywDSm/eTPI+MZgEIY601VXKiWdN6wOMwcJszVUMsGX05gTLe3WfigCrYrc7uieqV7VYOAMFhc"
        b"BCPOowaUSpn1xpXjX8k12xhyzBmiOUPFlmJuaQrNGjCrVJQBCoCgTJR+AbJQY5ThG9KCjFLUvCyay91ZKVGFbmW80f51GnYNH8G1DtVT19h+Bw+R"
        b"VdhgIG32KFApffEIw5K4DJz9qURJcm+HgDok6AWKAjChB6Y7+J2rRm+MQo+09hm7HbQX5ZUu36RosHIEElzCaOZEpLjMwPPVJgXbqzkYptVz5r1v"
        b"fk8WXhlkaQYLzs1LcjHJ/Tw+DV6Y15T39mbRDUyZ3Xov4L+ldwr/nXjPfbvTM8dLLYNZtPZV794luplsffR8d+hcJh6HUYm/mSmX7mKgbTTzrnHp"
        b"h0/vMcS6u7a+Lb1nx9YjQVk9LmDYD63nHNP0YMV/YI8O215cTQE+EA/We2dBmCRdUG97bsSh50mObMiYcUtvfatZmlxN4wjsG69mVjvpZDtW3KdQ"
        b"ssW+wqnY0D53kPKz1XBnzcv4x/DDNYUf0EKg6PjhdJmna3lE6ATy2mH84VrFH45PO6MPoFY3mEhozMEUQr2OPb3xBcs+uzU66p6JkqfoIFTIq8Dt"
        b"tYM7XUqwYaxQyV5QrR3D/xkGy6RckYA0TOmKRvjcIhttm7rDXyN3xGVa2FLJAXCtkRx3rPrspGqNd9islWl1injiSlTum4iiDNWj/yiviybodrOU"
        b"EFJwGzTV/TQHM3maUjJaFXo4OhzTL7oSBNv1VUqm5zTTw/86KqJJjIkF7sjpR/gVLKPZDAxjeNEY6nCSzu6wpoRGUaaGHrFnBSbqs2C22hRroE9Q"
        b"SWQO4HBuyW8Eu105TnVcyDJO9oiBAajWYJ6BSWfB0RI+N4igGKupGvPcXbHKszxkOJ2l1PZQWAVl3fAl/7GtzdeIKZMHLdBqvkbeuO6DtZuBwqeS"
        b"gD4bl5TU5kohKSmSTZV58xz8GuwZlez3SYkWYJ+YrE+ZcooNudSyiqgiwjYVV4SzVcDJUI4RI5/CBq2a9qODEhwN5EZYovmJ+dGoxRikEOO5iGgU"
        b"6qGsmkNxfOYaQyMj4EBqDAUlXGG5QzEKggBX1OfRwPX825//jJ4n/P1Lb8w5SSUag4A4r0LIqrJym+OoQf4T7Eg9xti2x1hObSZfA50i5yLzptsE"
        b"A8BroL2amFohSQalTVS0eJNHRiRxsIEzyQ67RlPEE4abV1W4+fgUetgyuMEDKye+T+A5u1QzA9gIAOJ7em96VoZAkMXesw+rp7yyAozOr94svZPn"
        b"5sFSIE8sq2FQTdxmH7gWU2VdkYarKTayCvIwKizVqW0HzfotlkPdbvCsHWAn1ErZsxZD2cYJgpoKq5C9w5SZMrhBEVZjtJhmOBsQMhlnMYLAer6Q"
        b"8fyK/HB4WJfe4Smm3T7EnNvxB/Am91y9XNP/Km3kxRgCjDWOUqxSvYq9Y0CmftKqPEqyTdmwI2JmcGIpkMTm8S+95rgTHleRwtUkBvvVWrEDFxC0"
        b"DZlt4ayRrtQbbOa3WsrGDgIvKZmCJHJNE6D+C4c3cEOUZaXGWXGtC6xqZZJz/ORk5/iV2UAXFg4tM/uWSA38e4isvasEgSPh1UvM/B5QmEQHkrgi"
        b"IBRLkEIYhomxMPJOFJhps2oWqELSTBmaWdysvzF0KB0Hqsv1hch7qFSfG8TT8biW7FrDXlRli47FeAKbeOsd77Eb1QzQAbp7H6oyhDZYTAEM6Bwj"
        b"VxVYilParFQtj+A1cb3G8Xuid/K857hVAO0c9OXVJIUNrcGpuvHYaIA4Yir4flNgOLh6obyxg96D66ktwoYd3KvnxOcvqnW8//h1FHIdvcNaFOgV"
        b"nVWx91czLlRAV/9MVVCF8LcMOhZJwd+2bfqAKONZ916RJGmXTzOuuGO/19FiP2SChdcesGY+GfLwiN7BwApQgKBGuKqkrApmkcch19KzAzRduVqV"
        b"iKpiD2cun3KBM0btlO3r2Aro4FfBiTMTuqdo7rkxOa1gTyMKWA/aVkGVvonT12J9HXavFRKrQpAOuGhqoETiRDqigyC02yRUUf8JDBEk1XJNvkVF"
        b"CFW9gg4zt8kpFNEdXGaNWU9/WKklymJXxYcehsbJtubyQx/j5FbxIZ4MGBpxTbY3rrfQA0YwQ4SOKdjvSSrw5AAZ42DNo3m4SWI0EiI6/kKRQDvU"
        b"jnVfTqi9ogys3wASJawY0zqssn+WoW8Ulh30gRaWJeJsF/ig6qDIeXsCcI/n6+/LsFYjtzqWKkl8UC0S5DwSuY5fKF8PtXkjuTy03DQ7XaWsMJ37"
        b"b9Q+VMFdXI9nj3mBZwg2cXkRjKp4I0lK7ZpgINEXPzsXJ37H8AGnJWoB4l1FbmvM+cNS1VYX0AijBkAchaYSpEYmRjyN0lfFq/jxPzDCXZWnYjEg"
        b"k48SBEwdOg7f4nTlqlD6XHQtvJFR026uCqxTWTADz0HzykaGL9rEU/MY9x8+mVeYeAPdhKHcEtaBQZJahpjlazj5GPOkjUr9rvSk6UAF6yEXrHvV"
        b"24V+66t9fE8cOzNO7nRxrBK2hg5NHa3dnA60Te8eKWOpbHAd3jILqah1v8UtbWdfimhX7iJ0cB1GDnL7fk2E4zxcUcsQKZgVLlwiRX6oUOBrmiLf"
        b"GH6OSXt53m1f3NFYPLYHD4f69y0RAUsECuvTR+uZG9zBDv0ePtzi35qvSzTWSsmaAt0Fyi7CP6i1t5bD7wn52H9stAHVKYvpMsUUvrwF4o3v6HgL"
        b"FUSLDNhQMSwYQZp6TVn7ERZtwN8+n5uJpJNGNe2r3XB5E4aYPYYx2zioxqw8FFLu7zewQGhAeflfqQed/MEgR9U0zMB6uQljavpSPdhNK4G7s7dA"
        b"rbpaVptB2FTTZHxhlleB7j1i4UqaMPt+xEkdDQbqip8rCxkDXH16o2q6rTe/wo2xyqP21zrscUpwRRr/sHLfhiDINsUSXup9oYxYt7OFYyk0mpEU"
        b"5K0jmXW4X3c1dLxmkm9XqcgIFsTEDda85pnm0aYHz+McfPX0TJ0lATatgGH1OccaMQ7aFhcE5YefG5ZPp5h0y0TQ30UDGkfv02DNki2ulqypL2Op"
        b"j/K67hvlhA0czJbJLNdaYoCWFPXHhmO0kHlL1bDxDOSMvMmBdwXD01elyVgbBEamqiXlMxf4xT5FrU4tVWdp45lCKa24BaukR+sr2KNQamgt0wz7"
        b"gxoFiDYgyT0seWV290g5qTwr8iW/WOsXF6KA/Vv7TjWfCVWCgEEjsHtjaptBDp+busRuh0/vw2bYkmKRxy/c/OWzWv7Sfm5kRjtyl5VbWctn6nRt"
        b"a5qTFqvcWECJV44Ar1VMxsn7bXLg26ssjepTdwc2u/NzbbnSK8mVxrWMKdYqAlRUixwu+HCJkyjVi7A2jEoiKkNw6HzUFnHQLJoQbQWDPzDHqrgI"
        b"9l8BBpplm1D8ngqbem7y1Y1M1UOeBzhGS9JUnXgh/lEFEppDLM5+Se5eTsdLewSk+HYzGEw+EDNZhlHc4xosfkC/MkSjVaCTi0YGHbQTfP5bD6kL"
        b"HtEtUAcL2B0IOfME7kQ0pVGSzXoC75WDied16Cw7nZfUo6V45GIbgQYx564LmDTQ37/Wb+ngXZGAAF6mKG2mcqgKK5epciOAf7NIVTFtl2D2s4VF"
        b"FYq/vHQKyNR52+pALl274Pl1e9829asMnnJ2C+XFQjO2jHHRVK0UTkAKYBZ1UrN+uTSozUAPW4qTcDiCwvIUXFm1xsMp56LVpfiombWyrH8c/EKd"
        b"jKVRLsQ92f7oo9C+DzmAK3Z8rLIvVLMQNa85UcyTIYfhTzqISoZVI2rd6xnN04KTylZjFLX6A9xeEWsXDu1FHn337ey9p+qkLA1MxswFiX1chnpV"
        b"26VCSrtWvMMeszJp1yjqiT6ucLk75LHB4Ok9g1pbCx/U3V2f0Tyj1ZgOoaufxg/UxfYPG4Ptk5xzHTsFMHDsdhCvx0gmvsKpclMN+gzGtDHnZPO3"
        b"2mTqawsJc7gNKuZkoXOo5vg5WkvVqZb2zEiVjbboHYsVz0Xrku2yWX3fAR7nSUjGCJVgF971TVYclR9c+5zL2C6j6TKocRU3Pa9sOutA8xGembC+"
        b"FFkclfR6NBg7TokqRdd2o13F157xNPZDuOiyHmq5zJYKqNYE5z7TQRkdp+4kDyYr2xKWbSlJfMTKa5LgO7d7aw5tHSVXW2/ggwIEiBXNptscwy1s"
        b"UJAabS9UctVjRCGVtjk15oNtI1vzuLRKLdkGZI0Vkr7fqJ9UfsZSmoogXWDo0jalFOoV7OyqYoGLYZhar+IrHaHQ4YValXqE87bYqPCh00RtTeVm"
        b"3slj7E27IPAfbz2CXxKXUeYZPIBw/SbBale0t77COyr4ehqwIHs/qtX5YH1t0KiwPTBQ7pyhzGHGLR0dKehYKZ/UpUOqbAEx6rikO0kF4egQj5VO"
        b"wVwrAms8ojL6zrF7SyL9OCbu03sb30hJ6XxOGEc8uPbtM98Wzd/QekKuh9LJZTL76AXdkKSvWwD5TDm+LsuS5DeKd3WkRE3xG3NbgzNJOAGEYEKM"
        b"HWG9Kz5fBwSoR73IIW/q5+oErK4FVFoRWbBpNBJcjuNLK7gHKopK61LRglKq6ICiNgON73XaKS12lNW/pp+7tcoDOqVeQrv0ng0eEgaNEps9rmm9"
        b"JJccGyPPHiyceUfp4TK7aofB0RZmRz2d6tRRxTgGWzb3mMiZ2/jcau7/3Rz49+jVR9e2MFXAdh3ui1eYIt7K1cRIpzXmg7L0EdLUOTZcz+Nc7Hff"
        b"a+696/uf1eFoIp5ckrYan6a10DRSkLjf9/fYVk41ke61Dm/hx1xZ6CwIxPHJAJZyMhh01RFx1YE2kMlUtrSimgkFhd/cPj2Xpgucs4swmqtsh8ep"
        b"+r9WkYWn9zg0UJDfSZPKwO6a3gpbUe1F14x6mGa9eSepckckFBOabPTu5uvGQKBC9nc/sLvb6Meme9FvFyo9eOLCXLrC59No8BYybtqslj5DI1Mr"
        b"tJZQEt23Q4UHFFWhcpihKmsWnrqfx3fu3ywk3ahQBPqSAbzFTI/HujnM8R6jWwznchExO2tWeYO+m2OxnKSgBcA5W2GdA01ox3QWDN+5LmLQCXIx"
        b"0lcP8TEs6+Ih/UKXyaGU7ou1ROMCHlXqb4dOXVduBrN19XOoFPDn9CPfd4HBZ6oYqhv8rkFxIa4BYyCGc77rpcgOjdO+u7ZdSl5rEJbe4bHvXITp"
        b"fAnUUlozNqolfUIMGbw4EKlLhkb5mE/POqZMz8JdWy91NRF3riF3FI6rg9hWvJLA+mmhjLYzrFxBbuWoHm+6+ExlJ6KSTcAl2s0YnNLXZTnXu2Jh"
        b"uE0oyhw8BzS2hCu6ov8L+3SOnYFYGCxbeYjQzkO4x75a0xHG6WvJSuwz6giqTjsuK3+wWYfa7PljT0o1MwtU8reWs2iz9t7FfPsx0gUd2QBCVXsi"
        b"YNE4efU4B0lpq3bVOFo0Kly1tF50HJNynYuuyL+lI1s0gQp8VFRpkgMPHOF6MPHQsCgOXOWB7KD+HJjQRQv8nVXK2HNnwihNE2r/OTFKuVBgyKn+"
        b"3Vf3Swku3ykg0CUXWFKqK5mxqMmutOhzNZ6+uVGdZ89Q1YVxVSo1DYspSJqglgJ/G1JhAgJiLhaiFGvbSUhzrBNZG+NUwNJYWptNagX3inE7Ti50"
        b"GFfP9tbo8sVBetPgfVCm32SZvr7Rf8ToDxApL9uNvROyO+pRTHHDa5UysKsdzmrZZfszt3cvMDQi90LfD+GOoKof3iT2JUUHtSGB3qsqCbe/LnX3"
        b"WgZCeaAvbwC6HxXl2K/VwdfvpihbLqco995O0RJ3f/9d4+5EVo8rBeKmdLuXO4auTNRR0GalYnuWXWltPtl3XpWtDfrCKYU8FCcNIgDubNCKIoaL"
        b"jp3p/YbfAo0YEdTA/kV1N6MYNjYCP1eV61YDcx8J3fEo9J2ONbDx5rLp0lw6aXxPDtJXPlmXbrb5cauK911hwcX7ZMLXyyqo89ec3LkXfCEc4RH/"
        b"yAwPEwFMDKJHQ3/40NngTifSSOgutW+iu8bi1DvVs73d2pd98DS9Knd66xghAJuozXa41U00UIdOR5dQhik4/ItakcdHV6t1Kt2U3tJ5Kzr54nea"
        b"ARxHeP+0Fcu2Ct2DcLUejWsEwPj0f/1f8OfxDfnzNZP0pjXOiEquM9KIJ3Ew/EH6S90vcFddVWAFFu1cgzkqdlI7iME6ymq44FfiPeHZkq53/JLY"
        b"bfBJ78cNK757kK4WWHowjNQS1OugCZvQW4Na78ioDx3paYaiumLfD8DSyqSOa7En81cLhTgJN77oqNsWzoDCBjYeupiGtHJVIulqkOrwTlNSvG41"
        b"/B09RgGrxtZqXgvWMTLNukReMIBWZykbJ5WUmG8gPDfzFkDDEtXpCZexaBXQEkRUWphBxNJHLjuEHwpMoxiMJND2cHHI/xJETTRgNhtEQScn/oBk"
        b"dM05vKEbtFuj0Y+KR3OoRVspDx6v6Ag4q2hLR+d9oerOYLXjiu6zwI+7zjlye2OQgXy8xBjKXG5ljnLy+r2n97zVO6F/kU46xrZ6R0mimu3toYZo"
        b"A+tRlXI2LHur5QaPOMfpt1CunqCdbuvM0OCEup9Y+XNfY02bttVqgUD+NHLugrNrss3NSNCQI3HKQ/ScW8HNacm+aOlt6qL1e4Ic3Cj36ki7gnvf"
        b"vOmWZtzqouuWfvXK7D0zck24nq9+vWRXsI1qwg/pwELPvtHKgNtRN2P1O4TGYCT+KP7zflvhXYpl7NBVV8DKQUJ74MrFU/1GyCcPS4hnD6h0+1Kn"
        b"V5+8/rTnP3LUBzz/Bmk8bJ10BIT+ETW43VEikyuGQW32sU8mtHBD7So17NciTZS4MPViqtOFe8RSH1jQ+Bi2naYwwF4YGWVR7FAH/82xTY6Ejzg0"
        b"Dk/qEvC2GLg+/VBFGBuQ+WN9xqLjsjJEeu2+MjRlltYVHMRDxSafw6ZWL9m0AR6uv2q3dmyirF3YUZ3xNMbWk0pjKwKzSK5F4nDA/fh53VjxTo/r"
        b"zUoUPrV3E9vt2VO2t69wD77p8jR1Kaj3ONPgGeZV95jUNuO/rF3k1uaQuIGhNVgzYBX4+6PX7UaKNbNzoZUes93IqFlObrmboyLCxSH/4xzNz+1J"
        b"jUdUt717OqPLl7T+6T7vXoCMA8Fl3yUPOhrPyWFaM802mf5Hz6h6oC+WmC4th+L4dKD+qb8hxtnVWX9902OtGLNWUHdtXeI3xCAAShly4NzikB9w"
        b"8xzJqZbL5/y+M571aH66zEsC0bpyckARlcdwtLnYEK0A+0KfPfT/Zaov4OWA8R3IeJ3RxvNVYpMJOn1PNZ7lUt6pf85HXcrK3QLxJsa8I2wqJhEK"
        b"yhqE+t+vxH/5TZTrza1Yh3dY0xb0/Obia66gImfERq/mxqMoxWXah9awuOQF3yA4j9Pt1d1VMc3hO/27fAHsGhgU/E8p6OgamsWolWrX5vwoohP8"
        b"vhfvIObav/5QIaBX8IAUeP+fJgWcfzWxk916f/2/3mOYh28O2T35f91o9s0="
    ),
    'mods/agents-green/activity-probe.js': (
        b"eNqlPGt32zaW3/UrkLanJFuJkp1X64zjSV2nk0lid2OfdruqVqFEyGZNkSpJxfG46m/f+wIJUFTcmfU5sUXi4uK+HwCU4VC901E8yLP0Vq2K/Dc9"
        b"r5I8U/lC/aCzKtXq/EqnqYp1eV3lKxXB8Iekun2mMv1BF6rQ1brIVJlFq/Iqr8qwN8+zslJRmuY3Oj6v9KpUhwB8o8515Y89r6+839d6rWP8VFZR"
        b"USXZJX4u1lkmH2+ixLy9KeqPhS5XeRbjzJ7Cx4hwXBZ6hX8XSUbPaYm/Z1F5hX91nFQGj6YPejYtdVTMaXihq/nVFGiugFvGO89jfVlEKxrHhyX8"
        b"w89VHudE9HoWXQL4FCh2noGbal16k+CZSKGcR9mbZJlUIALvXMDorUrpNfAwvwKGnvX0x1VeVIrnvTi+ePXTq4tfpq9PfsGpmc6z0Ig+/LAH8O6E"
        b"H9+d/fDuxVuAPa8KEFdYRDfvkyVB5GVfIWV99VuZZ31YE55v4WWVLOHjOkuQyTiqot6iyJeKhPGxSpOZEgwnH5PqvIrm130zuIwy4KXooWhgUUAX"
        b"RsXlh/HeRCULlerMN68C9fxQ7Sudllp5Xm+5TqsEZvBEYK3UZQkGV3q9WFdRkpZmMMmU78k7krIBDHrzqIgRDvkJ0zyKy3q58f4kQBIMsiiLW+TA"
        b"og+ZnNM80z2SqibVacTpW9bZYZFBTywbZrBpl2DWX9z98/zsNCxJ9sni1h+HYWi7wCTYBL3ePI3KUp0bo/BPPs71Ct0tOADDU2oFwz2Qw0LNUx1l"
        b"/ocoXYOGyFQEBFjL8kolZQJqj7K5NkCwtoDgj7glCByfCARILXQItuoX3q8f92a/jsejwdHkq7EaDOH33wd/TpBR+EfgQc/BE/6WJ5k/V4u8UHPU"
        b"DeMEciz7CecgxMu8uPXnwXg0UQ9Av8deQHJZ+cH4gDiZ9NZJDNTkZXipKw0PftAr8hyd5LNhtVwNr3QRFwM0+gE4t84GEJhmevCZ+hrZ9GFG0Fuk"
        b"0WXJWM6m774/O33zi/qDn07PXp69eXP2s3k+fnN28t8nxyLZKz2/1rG/iPsqTgoId0BvH0Jf8gGIP7woaokfPnn8+OETEaostUA7gbmBUUYJzE2R"
        b"H+AV/4B46BWZ8JfKH+Wjp08RUBZgy4O3+/sBAvs1DWSqqFtcIjyfvjr//tU7v0YWMDgCuFN8Z867kx+sOTU5WZpk10jjXv2qTP6l1XMxLtt0ogQo"
        b"/AnVe1IUeeE7lgD2+fdWDECp1iT5WYRBZRUVEOkO0cNc2cpCCzGAfAW+yVNYoaIyYP3k+OLs3S+kpOkiPmSMTEtV3Db02gpl7cl6QQ1ym+g0hjV5"
        b"6SQDz7QQwILzNC81qbWTO6Ryihbqr6LqSlj4XP0cpdcQECFGZkBaqW6S6ipfV+Aj6PkQCSAuLlHwZajOML9WV5qXV2TuyzVE7plW61IXg/wm03Fo"
        b"+ziuFVKCLBGz7w09Uii+p9A59O7VmiNnmLBLzB1yXdBSEP3B2XHJ8d7BJCxXKcQtpKQBFJINrE8pPqRfYRvuE6Q2+kxSm2rEe691GI/s1Kk9QAKh"
        b"Je43oMOMlAQJ6z8zJTQdLFKmgs9nG+4rNvjtIHOfV5yenX735uz4dadToI1QiIppOnLjFTMwmagEQlPdUAk2tVyRGBrGX0YQlwxNHBMoimCNYBnZ"
        b"DUxDZCHy5XMN87Xaq8MhplqACkxg+athxcrkOL3PNLIIlxGWaJUulihuP4mBZSiDRGaYA0uIPBigzRDmFd+rR9htxpMeazsCIz1UYwM89lZJ7E36"
        b"rdkrfAuEfFWjGR88eTRhJEWUgeAQCz+jr0D1qT+C7SRQmsAKOlsvdYFap2rF8oM44cxNZfHHyvcTnk9zW1ORWKpnqtsV2A8kPkj9AFNR6Bd4XBIo"
        b"xWDbGCrWQGYhmIKmjACuOzIfYbQCi4l930zoMzNBYDEbllAJ+oEdoEQKmJZY7/iIqt8j6vgZ6gAsBSBeyfMePm+XKlSMWc/N7L2JZG4Il/mS4nDp"
        b"X+VLk0ucqMVeUMdrAkMPgHZAWwnf90KI84sEazseMj5PjkBTGMCZxIUJiMvr18PbE2H8YDvo1FH4kvqqQYl91YC4CdH8vfucHdC6seyve3xXqBOP"
        b"d8nvCNauy2O4ehq0Y7/l9hTPOoI+a1X8xfyAJIpEt0p5RNRewKp3ZQ6KZV51pJcGp3xifyZBey5iIUrgxgffTHatlYJnBFy7CQuaanfln51TOOtb"
        b"oQ3SCHirfHyn5+sCGxd63rb7sVi3dJRk3G6tTxloex6CMilo5GxgVDJAYwjuh0WF7/0J1XfB5TcmbXYwXANjF37o19OowEdUmLhtG8VMTtRhOOyE"
        b"XiUWTBMRqVCB+DSGSTr7kBSgYtLFDyenF29Opj++mr7Aj9N/nL09EeQOHAAcn33/6vQHgYO8TyF5OxJMDuzA1+qQkA5ukDBWpVRTQBkHxvpo9G3L"
        b"VrH6S7K17jmVTasQ+3Or/uGajDXxdV0u9VrDhKitjh2LCCoq+kxnEGW3/o4y675yrUUvhx2J+yQNO/aitfvoXiFuCFzrW3BKnBAE6CNsr9KOT9FF"
        b"bkXEsknUN4MllzquOeMbUHMssuTYR5qhnKLDxTpNKedDozp+MfifaPCv0eDb6WByt9d/8mjjMdLxweDx5P62BdvSfl3xONWYS2Rf7Y0effP46ROk"
        b"k3cpyN25PmMGpEAARIh27JkXHmt6RW1tq64wrPOMEiLwMvK4NbadLBTZDRZax8MPex4KpEFFvvV9UvBMMicYd4oCMnooDESQe+pvh0QR/Nnfe/T0"
        b"0TcPnzx6eq+8tpOplf6SbJZ/9Cw9bxfKmHsIrN/qCUlffR4jKBG/a5fLqLjWEDWxGyqmn1Ib2j1BuW5EImEsUsdhGdcWEAOIhkiiSXzQlRrqqoT0"
        b"W+Rz3I0b4oehJ7sRKH+bghy76whaRQAK3N2B+5eAyddJmiLSvhoF22UNoaW4gIt4n8z4CEobW04Gh5j31CE4FawE2h0VP9Gyfa5eUku0vy99b0lt"
        b"LncmVxp3GWJskpd9dXOVzK9A9rcUZbEML1cRFNeoES/wQrtBKapplcyvqarPqoY+CJ8U04BpYH4vgOpQohx8/HYSuDhgNjYwIf7yAzXgJ2jR5tdT"
        b"sA56Ta+OsdKafnd2dnHx6u1JQKptaBiSUm9LLPl87/x4evzm9fTi+LVrerzicwVtim/Zr0QfxDkK9z9tAqao+BHYBTN/k+fX65UUEi9Bg6d59TJf"
        b"Z/GOWqJdQ5v40afoYzWkJvTZ+xlkYvVOr88+ih+bZZzggD9YOuMWKIJBTIcebSrbJ35rz8QtvMxpQvdUK+II4FaV3gQcF7Fh7H7M9XZyHc4sVKKH"
        b"LZF3aa9+hVGubHpCu0LHHX9Yu045JFwpLlutAvgCpVRuBDsg6qVM+ibwkBLtFqC4N8FTdf5oG1nj4M3OdOBsA+F0pAdbQOgeGJuLaMs0TCl+S1vk"
        b"f71W6GJBBLKri3X3ZgjY7TI+Vaq/1rfy6RX2vPL5RQWSn62rf6egbxWgrbJ9S9rS1LJlTvOFjz5qWto8zvEsgjbVKY3R2RNVSXebQDJbkV8WIDzz"
        b"mmb+ls9KqU8YCl84EL+vdUlHfA5+tKQku/wvGWwtdY1Ha6yaGToD7X2k0XIWR3wQcEBRb28EP+b8oM7G5rHZt+Czg+eHaiTb4cJ0FaWAV1bwkWXD"
        b"PIx4gVOj3tWS9aIKD++Q6gN4WIFcYAEP1294PcSjvKzEDkXOosyYC0iV9fwqT+ZaTirpfRZB5MAXgHy5gi6nOUHqN4QgxSUQcefFMOCxUIj4fgdX"
        b"BBMEAZ0sIoMHLIKNhZG0BwihBndEjE6NY2MYmARBq23FEVoDRgOneR2RP8NrZtQ64ILASO2brL5h85QTYZ/LaLMHZ7beLmnb27Y2fgX4wHRahTQX"
        b"wAJQl8UMgEYh2MBMXA+vV7nz+KwO5AES8JJKL1E24wnb9RwEjAmf4ccGuF6JbJGAusrlEdbJjAI+kJRHo3urZXF1OWzcPn5jGg5Mqcir80ykvrWB"
        b"CK9QLYYBZtDtbPHd2KPDSihcmQflHGHe087iqSVu/dL5osGmV7j/ufdkZJd1F1DFrVdAto6WPA0rtygtczyziCA7oSBQfsZJ+kTQb3iqEYEp5yn3"
        b"ejb9jboJo2HAPlJ1GRB65SCzlpzJfXceLgFWYDNEr4ChJ48CvmJQIYQjOnoPbB/QAputepgWobPivVYpPAN5XEsgWqW3rl2Sgi3bpL+b2gLFfboz"
        b"GaEbewYI1HtYz3C8ZWuK5BCa0c4nzpYqgps9dYglTV/us17wbJeO1i0Cg+aQ0YowBGYii91xovB4wxufHu7jIG5bNFVSa28m2Y2H9rWpfzVYuOHd"
        b"3e66zS7vidQ75Pwo2/NEIxEVdBybk2mzyaWg2cZPaV+Cst+diTopEG9KTm0qJ3v7q2Nnr7NiWlgdP1fsOHtnve5UX8ayDneelqCat5Rr3YPoqGI+"
        b"UcG0rHl3TdYZhHZiyoyAP4XMCDyMYkinJiX9Z6t/DuVcqQtQMTatKB8IbqAIrVLovfAIF7pnOrbVOvagU6XrGkDqKrrF3eqwE6swMTbEoWN2Cnln"
        b"5fwpTDtycicOU/r+PyreYDd1dF/l35I55TgWRrdBYrBpWxZb6V9lGx3WpAdvnYkEPZM9XaR07BCvl6uSQn4fuodyXehpVM6TxBzpWNeJaBJC7my1"
        b"cHk6A9tR+pvKYDlLLtf5uvTaTWfdhHVuFXjYSg7obNVrFVh21Lqn7dk+vf9Ex8Ldyq4M1BzfshjHxmSvJ1xrWo2jDJFEr03ytyIoKt+abtnFpFMz"
        b"7p71B40HjagGDNkskiynDVWv16vdbFXghhInwKAnQqpvYtkwItCg9/5Zz1xrpEx/bi6LNdcaP3lprLkQuEph3QtI0Nh9Ode71OFzKlHzhbmuRbfj"
        b"6EaZp778kt+GYGKXkFYwQ9Lh+1eQHL/8Eoh+URTRLe3XS8O1BQo4Hgx/Xd0db4brEOivBLBmzlTQsv5zdbpeznQRJuUrKCoudWFaOUMNt3D1kymc"
        b"DbP6I4gLGYXeIi/iPvYdJTHKL3CmsCwviOd8hn5OPD9grpKS/gqegBk+I7CQTyd4wLCMaPC9eQZM9Ig3Vm+xKUIaZP5VVJ7dZDaJAUpksc74Iiyw"
        b"lsTHsn8k1VVA3ac5PUQuzUhfja12tG9awr50chOS3Thbp6nVXNLhmWlbJ2GSzdN1rEuDM6wRCufKXTOkNXBl6ijrdpIXI6W6oGFMdd2OQZoso+1J"
        b"3CRtQXeThRwjVdtNZhdl1LMK6M5hmg7q2bQV9D3HZ0kOUp2au6YLDuOoMzZM0LloFAsmgoIFqeKCv65hMMa6xobFa823JpAlUtFt2yFXw+pIPVQH"
        b"ah93gdmr/O+gQcKepSEmqPXrP7BI/OMP1wj5puX2FF4IoP0tv6Updco0zNZvaj923/6NBSncNEt1o+fQ2CDnZxe1vGs6bIPS9XOClRbMTOW2r4lp"
        b"b/G8FHdELMTYw9ZUWrPY77n2eM5VQEttlNJttT1EiDpa03jIx4TQVeKYnQnQVhiE2suaBNXGgM0mN9qIwn/Atgcqs+8K29j0Kgha9r6KilIbe8/X"
        b"1WpduRbPlo5dHY8atp6bNu9I7T9+gsI/QFJGI9CsqS6+i2JuEz20c9x1vZM2B/2GDP5Q0V1nIkNWIKfgJR8ICYJwl3MGQARhO2ivKWi2DSJAOZFS"
        b"a35s88TRBzTsatuhgGs8EVaF11ERa9ObSjonNMto5ZhM4z9BSHdnHxwe2vTsEqITLvDFBgiAGkfddU1QG1S23O2PyttsrhrN4y1oX3/U877C3Zbm"
        b"wvyC7/LsjnskU0wgZsl3eplXGh5/XycFfQFhW91RQTesx97gFQbvwRx+yxcNJo2qhIqAwMPVuryqzaw5ZEE9m7v8lrWILTQzW9foWcGoCX/MV+sm"
        b"VD9QPx8IIia20CWsivt/WHUplJLvDddlMZwl2XB1W13l2UNgANfqg+xBnhuLkroOQSxHId5oJwV7GQU7b7d2cTZPa2aNGvDjfLnEunYBvIucO1YE"
        b"nmO8OvzAKvp2L8kcs+/R8biFIoTJS9/izIARM1ION6hPc25tu+GbLqWZ8RaVu0q5JS53TJTKuZ70EmDhAQOus1idfO3JVotTY6i/SdMynvbcpuFz"
        b"eKSX2M7X22sdBizw9wfYZu7wf2WL1x/9Md4bfDv5Nb4b9R9v/pD8Fnwx5FJbAmW9yPsXPE99cSdRukyTufafBpv3TtRoKb8OHm0fajk2K+CZGg7V"
        b"i3WVA//JHGAWYCtXzVe36KIcHlLiNpXCw27e0IBZx3hVkLY+Sjz9K4BKXd9wx00p2hzJbulmAR3hY9Aq8S2tXYbmPkl9VGO6jKwq8vR+T3Xijsct"
        b"2Wf8TZD8+rMAN3EdNxZxMHpxYbSJkdVnyKhxt3aP5Q6LKzGUWdizRR3FIMcZXieorbqJ7sOv1CkJmgSDsZY0I9aKAmM5qa+GauOo3NUhah2TgnRV"
        b"lNB+pKtGdOGoo02jK0FYv8D4c+Z/6yZQ8w2yOr9EYCgXEB91BXYP+YUPIpq9lrI7l2A386yuraM4xkNJpz1mRCFYCqDyI6Q5CgXwSC69/Yy3wd6D"
        b"N2Sb4XtIsRj0XUiO92JE8g2wMSUi3GfweaDCby62CJZ4y8UZh1jcIvCoZKjppbKraharN7HsmEvbx7BsGIZ171+FuGF4WeAB31FIN3cq/DMxDBuN"
        b"BYGVNhFTXTlwnqMMOK5JMAmvFfGa8ufhfq2DOyoI+Mo9FTZqw3ZTG5Uz90gmsBg3kJ1ZiZtto8AS5IV885CNwyc5ApP0ZPdV1FmrVg4XsGdiOTQ5"
        b"JEju0mseqFxpVHwTlT8lZTJL5YZJhfeXKMejBvEwdZFkkFVAiTy6BJmBpbnDiM9aEhdsXoFZ4j17OQzfend0hIn8a7XXzKirDHfJ1oLCUMPBs91F"
        b"ncRkI2IjXBAZS7tPAdKWMgsU1qxhfNszoKks6ITiXs0ZlTwwmjSmwijMMI+Gsk1lF4jzqyi7pLXMqp3KaOXutuhaw4YIxm2suDEduanQRS1T5Wi1"
        b"rdRGlYIHT9kKdvJ2/WuynMlUdv0tQkEnqug7Q/LC7i3swCFUnmXv5NRwt3YstVq+v2WdKNnmsS0O1IS7Zmex3N5fi2Kz/SKfm4gh7TLuMJ7wvSQD"
        b"77RKY1sQY6dxwi9+9KmXwisLB67PGNIau9hBGzBWKwZDualggcQmKBwYmGf3mWsrWtluHpCMWwBmqNPS5bNt57Wo+UO3CzjzOhzAfNMMwnbbeDlq"
        b"SoUAdds/8CsqaqWLMimrUpVXxCht0EKp8VrrlaLv+tP2GkDxd8OhOKzwuyfYqczWkLYGUBHyLTOzc72eQYF6Knfcmo1vucQcJQOIb2nOt2Salzc5"
        b"3rR130FNBJKkXfGtdEPLbIfDSmIharWv6Lv8dki0rv11mKlEsKNQtuKOoGwIwkUaVW+ps2zlW7RiNwzw3rRyU1d3mgMrtPV+FBrskzrJ1nscZju7"
        b"/iaIbazmgggDyUYWdcJ3cl9dREM3JDZEtQwd2MqisoZu1gFpdJHvoPmvCLw2lsAxwXEjmjvFJ/XS7hiyzL4bkddXUBbJgOxPqs2EuNrYxZv5Orq9"
        b"AVffjLRLlGWETRusZkXbWtUbS6Aozi0/jWLf/n8UAlQ8Tuh0az7ZCNi0nHnmPhvm8P8DuKXvww=="
    ),
    'mods/tabs-green/main.js': (
        b"eNqdWV9zG7cRf9engG88yV1Mnf4kdhIpisZpp006bZ0Zp32oqtDgHUgiPh44B1CkovC9z33oe79aP0l/u8Dd4UjaVjKZWCSw2F3s39+CerE0jRMP"
        b"4u9arUei1HcjYe9mI6EXcqbEVkwbsxDJbLnSx2+1Sy6PdHtiPp5WajMSr4vGVNW3si6rnQMTaVV8wi5loexILGVNf5pVPRJmqepXd6qp5P1IuLla"
        b"qJFY67o00MbOZaPKkcCeWTl8V87pemY7KXPVlA0kHE1XdeG0qcUUR9PalOCiy0w8HAmhp4JXrnNdiqurK95olFs1taD1S9BMTSPSwtTWiWKuq1KY"
        b"qfBn+GujanF9LW5uPUchPOnUrGqw9EKZkKVeMgmJZYJOGH+jzS3+bxVYVdXl0fboSG3YSKWaylUFLSpprfhBTqxQG6fq0rKH/IVq7dJWEzfXNl82"
        b"ylpFqnh+3YZl32A9dlJeq3UatHTNPRzjmcArlQXtn16/+iu+NVallSlk9dqZBsGQz5T7zqlFmnjKJCObJA/bJLuERwrpivker4ftJV/X2+NJvPnL"
        b"L8LdLxUsHa8+gYMSM/lJFS4hkpdNI+9zbflvGlFm2b6o6OJrvVS0KGRRXIhTBI9TS8ufpOM/sDB9EFvvEvxzciJe1Uo4ORFL1Yj1XKkKYYB75eKl"
        b"cGZVzJcSsdEIuzDGzY+9eRGSYmFWViFAyVELWd97bnYhYX11p2pnmeVMWbhdXQiJ4CZ/ez3B0UCw5wo/skyRygnC3nM6fy6Wm4zIsaMsk0NPXEZU"
        b"pp6Btef0VuGWYmZIJ9nd5MUpTtPFPbOFQfASB2gG/5+dnoqFFdYIJSEWiq1tDkq+f6raSCMHqrxUlZNj3FnZduPAVn6fUXrvLoqvYW/EDPSimL1L"
        b"xIX/UiPIkxCSbW74b9so38jLvXdHMNMaK7+XDiFtupDGBb+fo/LASFNkjpBNo+9g47q6FxLeMXfYSiXcVLx63XtV10W1KlWZkXOWEu5sucE7MCVl"
        b"q3WygSelQAa1vswj4zCz8ZKkc6VJ+IAqOZJJ22Nhc+lghvPnp7QW7APLfEI7RSG+EqeZeMXxn6ME6FmdolTuh7HYhusywyvi3n0Hm2dXPe/LyIS1"
        b"4jIBExIf+AKhcSHOT/ua9Rfp5jnqTsqMMijEZ6ILUOJgGWGTDVzlJR9fCWbhVfc8PmEeLRWLfvas/crsogtEcfOoiGlT94c5MkiXittLJbSFcgu1"
        b"mCj0EM4Cbj8XIYcoQTjSEVEwIO99bFH9jS6UZ5gWlaGqCqtoshySRcwp/2uVIZlQ+ql5ESNECNHSR1A2qjAN6oB2FBv2vi6+J41SluG7XzUSE1Oi"
        b"46laTipVxjn2hOnI4E+YdGjk4EaOfN7O57osqT9x7Yd5iPE17O4o6q+vo5ZA3Jk5dUIqtD6ZaKXP5dDadMNe6Sk4oNHAFLpd60sx2Bct78tQmVEN"
        b"ySRxVwpXTD3/jz4ST3qNdC0G9b3XqSsA6EQcvxHdTXv+tr0sAISsSflg3DykNkKaz6NvtZwuBqp55fgwWQdGjlUQu7d6YDkjGMXp6iKqQ+IZJUfo"
        b"LLuswZJDPPGoJreqol5HOY5qUbxFfPPFjsmPWGZcceGvhJwfnkUA80ldtscSJtpGgmEjNTiFgFGHTkVn4ojrq3D7d9tWxr/RzQm14QBbFE2VOmBK"
        b"LdIslOM0YwXWps4Y4AkDeIWbOoUUrT92qKY+6fpCGtt52GTinTx2FIVS5ICvBr7K2UPZzq3eGaPbHUV2w+yqjY2Y3ztI+7I2gFJ2B0qNPOiyroEy"
        b"eroDdLoqBxxaqiYdolCfpih1bQMMuRInpU2znFHqUlx9LZahOgzpEUt1S3+dO4KejHljolBVrjw1s/wOKm1SQhrgTJX5EG+Ocd956OCNp7klSB6V"
        b"ppaqL03tCophEL23x/L7KBmeu+pEXx7a57Mg8rzjChWkfX1F7TiC0uHP2JmxJgcOLjvAKs7A1iIdo+IX0A/GKTY5rY6XjVnKmaR5Zeiyyco5Qz5I"
        b"NU89E+oTkgcbZoDpDH7UJbYz9NefVXr+An7FFDau0ZRS/5lIoJodF4CdFC35TyvrEFT9QkOTiCpTnHboo+PCVKZJXV7qRZbPAZCa1JJAm09mWOaV"
        b"HVJMTGrGfLIs2C039Zhx8BjTG5UbNaW6RnfOaK+odPE2Dffxg1XKlxwYAYiZ2qUN/c0OTUQ3IwMVmLTYJsO2RSfIn4HHIOY5RBE9BfUalIslAIWZ"
        b"NXKBZjlTVJgR7h882ZXJINCzCMpetyyHRHLlzAL+LgTxqOWijfFmpUiT9ORHN/ln+ezpCWxsXeppMor6tKUn+VNJlRQHTn7cp852NKNFMkUn+zqo"
        b"6LSr6E+jFynL6MzAR7CQ/KCaha5lRWjLsx9C8zD7+2B8A/McP30g42zfIHzS8y+zfLlJz06zfCaX6ed9vH2+F5px8HJ8cVifnedfZF3zQaN5SaWP"
        b"tKPGgt6xsqI0NMNwbjJCrzG9NJUGRiN3Ffi+XNk5d5yQzDTxUP/rGOeYcOpUi6/aCgA8VpHLgaoQr6TKuJhLjFdpyt+6VH54TE2ghMckR+WcWnLW"
        b"3yifACDi/mdZ+BTSquhgm3BhBx5wyJUG3TSjbByQNFJbRjE9SZSkA9I+X5l8sUL5ixR6V9JHJIezO42NcrjC7b5R6MswLnFBgLIrQmuI73M/NDK+"
        b"9/7uYAonLSObQxqtlr0+g6oQAVp6MLoaqHL57seTvhHwOQYZhK6Re92CjrSlobLT1bc4orvNqZBr6jIXAR1TX4365oa03bQvU1xgCD3uwLEewpGw"
        b"CDHGpunB2rud1ujZnK00foTboqe59AFzM6HFhapXOP8WFyDsaJarZUIPdqWb0xiJAZWYYEB9oDT0sxoIMAbPlLuINB5141gL/7f0346HOUG/MaZS"
        b"sk67OqULBpNdrvpWErZR3xBO1/SK2S3xAd8xzz7baWQ+E5AU/OL5jiNxHnhpvhcv5Ga8Ts8+R6lDMa8LINC0bW1F/rMxVLqvxZunDxTNW/GPNzRy"
        b"cLneuWSRh7rG7wZr08DEs2TvknSrBK6wJ0TCtjv2qX9il7quVZODJGk1Pz9QYduLBxkgxcH0S0zzH1BqAgj7NjxmDHdKsN/X1ZuIFXnR94BPuYy5"
        b"m5bD7SGxe+U45kg9h0fzqOvsw5hHgZFH5UGXeCz0UEnacw512hMm33FH16a3MappjCEU7+ezFKFN7xgT2bRvy7Q/EklYTUBA479/Jo+evV7RZCXv"
        b"EHJoDJXlJwopSkwcM1Ue17JpMCi1rKlDTpR/oqSmiT7HzdJzDVjU5pGWFRUP+70sw8S0BtyppENnWfgwWMjC2ISK5NqjDL4C7VD88caTdT5FIUXH"
        b"VKqmBboagRE5nepi7EWEcLj2D0nIMWAJ1Cwi3aG8Ob1FuXzxWSZOul8HECGUeOIYE4W/63X/RkKvXd0qOQV32BDwO+2i8ALDe+wc/5w09IQfmjP/"
        b"inNoz0/vA+gaXiNAfZPneep/3EiTLo/z+Fn9JpnqStFgmHgEYpPb7Lbz9J85Uo4R2fS25V/AS0PvxgL1jGbrb+mnkY+t6NijMKupQlvFNOi9Gv3o"
        b"ofkXj5tkpt18NUluh1N3dDvqT+TGvacVbGTdgwshr7TDytvoWf5Rj2F71v/m0GDEFXp/BGA67zNSdPBGhoXB65j/Neh92NY78+lDh21fMLb9wkPb"
        b"58PyuoNt+ymrr28xxuVCaGqGZ93E+g4sF8h+K4p7XzUcgIVQFvdAFIUBmftXviMxcPlN712htv7K165BKd5p4QcmzlCEdx3PwJ/KFHV4XaPDn3YT"
        b"zbJKB3XQB8Kne85n63e43YP8yR7gb1H+/gi9D2kPotUeLfHE4geR8MMNP8jQmfaHnI7UWyIOdOpv4eesJAT1WXz7eWuPnWuGy1OUTSuzHm+CDqiv"
        b"hDcaODispNHENIy5985Ze48xv2X0GmDK9hfd1L9hLXADOpvtmsd3QG+ZWlHkJc86bxzCxiA6fj8+fo42NlcUPhfi+dk5zYSdUEY+e2U1tIEDaLev"
        b"i2nfK/7QfmAUwsv8r0chHxTWtpoPiGvJIOd3/UcWGbbavwfltng+bpqh8WQfkBzIcOCP2n3rP7Fcv3FCKd9+OSgbmCUgmz1Brb8R83qBICS/7QAc"
        b"j40Acfx44UXTRHeCnWMcHKC9FzRVJP/717+7qOFq5pnknZgDw0Wnitw8UpU3vSpPH9Z5e5CGDyI9Du/z/PMZ6yo3yZa0fbOj7X/+e1jbVpP3aOsx"
        b"uT/wq423D5ZZoQ9C6k+zQ+p6pN6i7e3R9uj/KTX1cg=="
    ),
    'mods/workspace-status-green/metrics.py': (
        b"eNqFVt2O1DYUvs9TnIYLkjabnekuFZp2kIBSFYkCElRcrFYZb+LspCR2ajs7u6KgPk0frE/S79jJ/CwLzUXi2Mfn9zs/9745Hqw5vmjUsVRX1N+4"
        b"tVYnURzHr5SktsFL17TW1lGrRUW1NuTWkn6VpjJknXCDpQthFvT09e8ZdbLT5oaEqqhq7HsSlnppSqmcuJQ2j6K3uLvaaPPe9qKUR4HB0aWRUq2o"
        b"0xWZQVlIaPhl9HC5ptWaZa3uW1rJa1muFiQ85RrMlY7qppX2xjrZsaaNs6Q3KvMqsKKlNnIk9epa7HQdTjOy2lPUzeVgpAXRlSSnI5xj0+gOcnqj"
        b"S2ltTo8VPNOoy6BaJ8o1u6YUSmkHq4UFC8KJkb02TlZsuRralvWIWAp8RK2ECDZMuFEq6cFRo6A9fAv17VpvWIrA5e5CGthDlZasvfMKwoWEp5PO"
        b"NKXN+xs6q3VbSXPO23SPPsRlP8QLmn+fn2QUIyD4OZ3nD/HDIcHfDyf57GMUvWjUcA2FRWXpmA39keSVRPQ09DXUt8Ih2vCCfQ/X93ZwTbuizVoq"
        b"1gq2st6ibWWVRz9zsLG1smtPdt9694LOx5pvGWZOrz3AvE05oyyKvKeLoh4c/FEU1HTsQfKeFa7RykbRuPeH1Wpaazutgsjt3832wDWdjKJ79EaW"
        b"WsHIC+k2wJkPutvoYPQxg4Ks6HrAaAGQw/tSeeA5IEZKb0HGkTEOzKYzjiEzAhKBTBZldpHSMLUVvSdQ8toxqvPo3fOXP796R0ua5fMHURRVsp6y"
        b"I+mFcQuqkWMug7d0K8e/lI4ehRX9RS+1kgsPgKb2ggKl3+HHSDhRebJo7x95pKqkE9fJLJ8hSRuVzGd+6T/0LbF4Og7s0hT76agfwFS0DJTkC4ow"
        b"UfBeoHADlmeNghl4ne902zRuTbqXKol3jo8zOLTUFTC/jAdXHz2MU04dPttd5aduZIsYLol5J1eiHWTqq5FfQpa/kzOcuWolaW77tnFJejZfnJ9v"
        b"WTVVK8EkcDs7OafvKBl/Ts/Zqy0UDBspPaJTkq2VNEtvu9gO3USWeaYhLx0w2xYibBUCkibfhGPAJLetlH0SwJDu3boYb13cvgWtRgr6aTmJ+N+g"
        b"T8hKprtH01XEiZJR1NGoKaz4nG7EAGrI1zFQi9Ihd6qmdGfWmRB5WPHhY3Rn5MGwUbX+UvD5bGcex9j3IYT48IQfJTqZUZHBarSopafMGc0Nl44k"
        b"XsTp3TBi+gkiBxTwdiA6FLS184xFsnWMwxE6s/O9QDK8mDC/lC6Jf5PdW96FsSOKxJVoWnERcHhA+Hg6ibeB3xGjuu48/nU+v6CdenlA997Jk6Gu"
        b"pbF3nDxFP5PVTsXBooONUAMetpLuwhfTjuCZABN6RTE21v26sI+d7ABJY6Vw5mZn4VjHAztubkr/KRb0+sXT2en8ARTTPUdZtKHda9WieYX6ftjD"
        b"rGcpr0vZO3ruuT4zRps7kyj7Qv0MauRcESfbAQFpUICWYzZz4cwOya8a4wZkU5iMUJbGu3s1thMoyN5J4DdmlO/pXAhubC7M5dXZfFudpi2uT3Nv"
        b"+D6Rr1foq2EaeBs6FEYHboDclrx3/PCFtjWK4ZzzHX1jGuek4g7UlGvf0D8d//v3PyuCRSBcYzTKDxXUGEKEW+fyuocMgMEk4Sz1mRTIvFJ3UMaf"
        b"RqTDqeAFH+G99f4hFmpv5hTRHNXeOMulJYl9cYrTw4QFy2zkuNfEsv1qtqVn/b54+zaa97H0zH+AwcUOnk9ePJvN5pw205AHPyo//WCUQCmskU1h"
        b"lAxjIYdlK7wX1n5u/WAxPzMc/KyT8yBX+L3J2VtKP3Yv97ITRHnI0bAeM3XPiFdvbiXDyGMbiN5wrePpK6+GrrfJNGR6L40zJt67EZM/H9N0P4lm"
        b"QDuCWBRcPzHnLZcUFwVjvyjiIJsDLK9RkUNGpNF/mKn6lQ=="
    ),
    'layouts/my-green.json': (
        b"eNrNWNtu4jAQfc9XoOwrsCFFiO6vrBByYiexcOzINlC24t/XN0IuDoGWdvetzEzO8RxnLs17MJmEGIa/JiFnTIZT/TsljCK4zTgrleNdmZSRghLp"
        b"sBJgasKU7YC4wIxqczRfzBerUNnPBkOeKmRRjw60wARypIN/m6ctbk0vMEQJ4A66gZAysi/p1d4DaoI1ABMOKKwfa0EmhKW7titlVCIq63xrR8kM"
        b"2pHxnahAimZpoXRBs5wjdYZG7LmFJ/Af1Aer3pRtuRp86ogpZMct5CBXgZLvUeAJ9CTr1JsRLKTwJ93RcVjLLkWTRivQxh8R9qa4TYEtdF/WnkjD"
        b"8loJEc4LTbUYBSmxTvw1Cm6EDQgBcpXP1whhof8DIRq/Ng++hpnqJYh/dfFNO8XFWSU8WoTuNJ2C6uZ4d/2uXgMfwuWvTd2pehj2+Xi1DjqU7gaW"
        b"y6sBmFaxjmpLAtJdztmeGkmsENeuyJFiAwnRhBkgwubpCDqtVsv5vD4rQSKedtMa7DOtNX5+a9VqzRIGT/4kLwPuwz21MVCf1EiUiKaRpBIfUO9Z"
        b"rRWg/qahfAUC0BSLzzvC3L5Lw+KNOU/92BwdECDm7OQITiIciCsure0lGoiomMDSrSaSVb5jeA/RqbIf0TJaRyCKQn8w4ze1OmIoC92Bp0NaEsbN"
        b"LVugu0+ZsXQvxnnjMV6Qpvou7+blAGJD7EUOc1Ap39rr0zulrwV323D/930TWb9tZLiOPNvP7Wr1UXXp+m2hxysk8NTvOPUQfeMIGSZoqERGO8gD"
        b"9Xyt6ARJNUhnlngg+vxIxY9kmBaA5v8mxwv1N2SZY1nsk29N0lE+lpzHuvG+2G7w1K/oaL1vHlhrzZx/qVeosaU2Xkd9j9mtXqO+p8AQmoK8uSm2"
        b"jqs6AYSY5t3Gd2mG927OEsi9+IKN2QJ/YqeK13euuwMraOBi2qPVfVXApfp3x+RYO8XPEkiO32ZcLUbzSinrvjZkWNpOfrCj0n1oQFzdNCBbptLF"
        b"8qRCovkqbvuud2Q77cIt2ou4Ph3EB9wc5t3h7RvW7gRYEvPpQvmonnLWykGW4XRL9Koirsxuci70R4BNcA7+Av15kyM="
    ),
    'themes/verde-neon-cyber.json': (
        b"eNp9ksFygyAQhu95CsdeewAlG9MbSeQlOp2OQZIwGnBQm0Mm716FhGDGFi/s/7Hs7i/XRRTF+4JXR6N7VcYfUfyGCMoQjd9HdNBGBIjZ5VArasE7"
        b"qZUlOCe7dOkI702rjZXTNWOYOLlQrRzEz2EfjWUoJhhZFNmr0w1sfBgkOpoDeh5GiGb3PhxFKF8GlKGQJuPnw6BTl7ui67UPM2AsaGOYNgHwIcAW"
        b"JnUB8m1A2ZRas4boy9mia23awYGrO/C37f8aP1rfm0PBhUub2NjoRv8I5z0GtEv8KKaQrXCXYZIQnD/A6ZkwcWavTTkLpGr6bqb2ue/uBYDRNPOj"
        b"lPJsVUJXFNKHWnAuVPf6SDz4fjEAEZw83TFSHZ08+dUXbap5sq81r8TDy/AtlVqJmS5kWYuZWXpVKX1RIRnAbXFb/AJ26rWh"
    ),
    'themes/verde-neon-elegant.json': (
        b"eNp9kk1vgyAcxu/9FMZeewCsFXcDkS+xLItT1hEtNKjroel3H4IY17jdHp8f/3fvuyiKP6q6PRs9qiZ+ieI9IBBBEB8m9KmNWKGScFQWHvWiE/Ug"
        b"tXIEZcdjQj2pR9Nr4+ys4Jwib1eql9Z8tdp+7SGEJczjw5Q2xQQTJ0OAlSwv0OxiTjHzb4ucAFY4iTgD2MtVY9GqGyt5SgEFThLMbYR/T1lOuJM0"
        b"ZUnpyzBGeYmdPJEypUefIeOU49imfvPj6U6b3k5y99X+Xt+/C5xWOJrPqhaOhHV4ctVX/S38DiFGBCWBmEr2otkAX0vA6hZTe9o0m0Cq6zhs1L6M"
        b"w1wAFyTJF7+RF+emPEOnxa3qWqjh+dgLeH9aADghAMkyjFRnZ4dbe/umTRtIOPI8TKfrdu7ud0yjldjoQjadt3NG7U8W7FG1St/Umljw2D12P5TQ"
        b"sAw="
    ),
    'settings.json': (
        b"eNpNjbEOwjAMBfd+RZSZIlgZ2UBiQsyV27glorGRkyBB1X/HDQIxvruTPVXG2BdzsDuzXW9Wy4ycyUUFky7dSNCO6BQkyahsLlnPlJrRD5Cy4JL3"
        b"MEYsKnjyIYem00Qgpr/jcL8jCFCHCq0DudnC0xVDQQ8UhzUhU909WxT7e7bYI6a9gKdoTkz8cdk3X33GgdFcDraaqzdGM0BQ"
    ),
    'mods/editor-green/main.js': (
        b"eNqtXFtz28iVftevaKM8GSCmoIsdx6Eia2WPPeONL1OSnZktxyWCRFOEBQIcABTFKJzK0z7t09Y+7C/IX9j3/SnzS/bc+gISkpVkXVMjEGic7j59"
        b"Lt85fRo7O+r9RKtxlmul06wpK5XUKmtqVS4K1STDvioLft6jBjpVWaFmeTKCG3VyCb8XWTNRydbOjhqVxWheVboYLdVookcX6pe//pfKy1GS50vV"
        b"TKpyfj5RiwrIvNdXzUuiCl2W0BWMYpqMJhn0BtdIrZ5BJyrPLnXNLfh1faVHPTXUo2Rea1WUPPjj718x4ZrHMyiLgUqKlJojtQnMCxrXTZoVMU26"
        b"0tOygd5gJKrKUngzqc4vcf7DpNaPH8FEm1IlanrR6OmMuymgMVKDBzjiBt7QDVwmjZpequ2xms2Bd4ZD3I+hVkPzC13g06lO6nmlU2LaZF5c1H01"
        b"GDZlEp42VVacx+OqnD6fJNXzMtVhHMfDJcwsigaqvNTVOC8XNfVfNwkwuSyQTlIsG2DfucpxUD2a/OusmF+pUTKDuakaHsIUaJI1daNg2Hv7T9Qf"
        b"smcxkEAq35ULaAoLj+MtZ7qABQ6pq4nOcyIKHalpmQLZQqXMhzqZauZ7NS/CKOoLNaUmukqr7WQ2o6bJMC70Qn19HQCBoB+wyG2fV1oXQS+YVeWs"
        b"DvrXAfIaHu8kw3pnljSTYLX6+v+VXi8oC7iR6sttkTrpAnsh2cmEwyiEX9dWNsPJyF7nIFEwcWo4jQ5UMc9z7EIXDa5wUZOkTIDSqJyCYOiKBUK4"
        b"i+8CN8dwn7rCQcbqB+SikWoUJJyDUQlkez3B1U8UzgNa6Tztq2Y5w+VEVcUVqufDadY0dAuWEBUaNYjXtRyjfiM1VPHQ8DA5T7KixyvJfaIMysCg"
        b"k6gHglWk3M2aumY8UyDO2grDRsUH+UA2u1ksMhjLYoI60KgFKFqtG2ZJntQNzQiVkKZ6oWcNvlmDFug0lKWNKz0C9gaRqlE1x5WuJ9QxCmOlcbbE"
        b"BbZJapRnowsj2n/QS6IO3G2wZzVc8jzK9EB9h3JFClojh6tmhIpsWQACB0JwARTizzXrW1nkSx58rUdNRkyBVcUl0lczuEWrBt0Rd1h6UUz7LSHt"
        b"q2sVjJoq3wZBVS0BjtG8Bj15XG08rnReJmmgVkKe5hyMpimQUjt8VQVgKWswbiSjuHKwau9OedwJD3s6B94PiemD38MAn8a/B3mdwmI/HfTdnIG9"
        b"n2lWCVg0mFZAwxNrCyasQHFikgOQo5KFH4VJjzM0QlWVsa4gj4Cb4zJPQfRRDWI1kC7fwq8BdKpZ6EEmqoZ1xNAjUQniAB0HqDB2BTIFlqzSIJDQ"
        b"A9ro50wtjFQo4yxZyRaTMqepdrA6IgmvjXyTKkzgTo6Ke0wmVIOLSxU4ooY4qnSupyCP8CznGacZWIxmNBFOgF2nXisQIJirYcLoKh6Xo3l9xuRD"
        b"UK6mAlN+Rnd7LP/LM+iMvFPwgsb6LUkMaXhZnHEHVjFoBjtOTUg2oh67vmqa6xr0csyuisdfaPAloNygQyrkHsgSVLqZV4VdZ5kivUn+KilQgVBV"
        b"cJCGQ3UUq7c6Q5EX+uhxhxoVEkxidcnIIUEPUYAVIZcFZnypG/B9zqwTbhjIJNFJJ7l6Dgrw4BR1tkGj2MQkqzzHAbIc+ArrRkADCCTFOUOG2bya"
        b"lTXbxEpvA620tqa2B7KQwUKJ8cJVSpYKRo4WEoapx4AvUsI4xoKcAIFt1Hs03wl63wbIIDfAFCVZDi69j5douonRo3Kep9RgSFMhhx9Osxp9cU/N"
        b"C7yXDAUGzVCycSB76k32jNobmASGFSx6hK1QKBI0pAS53n54rRAciKEnbWwI3CSos/BfPUKxAd7XDRCkyRWC9UCqjRW3BgQx0kSFP2RFin5mUtZN"
        b"HcEr9QLWWEgTbkLGGJtjp0kQLIi3sukMbCjYtj9metGDJbpUK7amwflsnm1fZE1w4Fpdno1zfdVTE/n7qgB3KX9OmcssoOYv3WyTRJjl0ySX02tx"
        b"sbeOPRlLwsCz8bKHkglDKKeIbMnr9FDkTuXSMys9hgVAHa2qpmbobeHGgvhmR0ZyDaNC9m7jP8XkcBVBfMhygHCCoIK+6BxsRH1ATC5KtNkamO8M"
        b"OAgdipajhbiaDTuuA4quVS92aDF1fMwSOczOzwlqJOKq4D8j5SgnuJ5NWbJAk5SPQdyQf0CvbyCIRAluyVEJ0Z8PwX7F6nk5LyRI+PD+5fYTEs7a"
        b"6RqZaqTjrws4AxZ5QKoGG9cMIdTj3d2LbdBpMI8NmSuYCcrwaER2l7V3L95Xb57hLMAYXBBLFzRAmtQQGMPGjsZKSCfeAieNgkILoU5eHH9z9vrV"
        b"m1fv1aHa291/pH5Nf3jlEBRPEfYyQrkJkpDX2iD8/MXb92dvjn8Ewvu7B7Igvg6B5b/UgCX9wINQOmN4lIYLXRU6ZyA/LAnaMJonK1qdz8lCh4Ll"
        b"kQ+E/CNLgNweGBEYUXh88i2Op6f2ieemMbYlcmhIF/hn/zePDTl21YQdwM4/fLzLD8ayyM5fQ+wHkgsSnSyR2Uiw0EmlHj2hV/oIhUGsGjR6tmu0"
        b"hKCulwTeYG5odJwpg77NUIh5ZvgLQlfsqYGNaIDFAKKBqyqMZWX6DKZhYnrcQF9NOQc3k24s1Zt3719YKcBJ+kLw4qoBC4uA6Zd//0+eK60/CC/A"
        b"hvN5cq7Z2SOSIdOrQZdtVAYrbIx0QjILESKsM/p3RmPApTwDJtczCLTQmKA/qG3YG4Kw62YUg1u9pFlnFQF4nBr43i2ew+vjt99+OP72xSlM4HpL"
        b"qc8AQILPNaCkqbscucvP9ZW5bGp3ZW9O3d2RvSS6ZUG/AN/36NfI/oTHsyX8mi3hUYUvVfj+eQlX5yU9rydwXUMYhhJvr/9sL6HJqMY34f/wYNJM"
        b"c/iBf/iX/QENpxD/BNMUB5teySXcbkp6B//Ao2VCv/AP/vJ/1D/hD/g/d4udYifydzSb4dVshtcjd3l1Za8nrsnWCmRFhGo8LxhfG+l4Nw5xsSJa"
        b"GF4uBHeHim7H9SzPmnDn45/+tPNpJ4pn5QzQ69GRCoJIngHolftxU74uwSE/B3sRRgdAj0GbW/+PQPoTvY4SBh5oRUL83hfbpsR0xKjMS/DsAnwo"
        b"qyFODSMsulY1qBWYb0DsmHogeSXNpug3ES30PXO9BJByRcHDgRoQkTAaqHMKD0llNRjUJhtJ95zAYGUFrJGpKpnO4g1WMtnn9ErYMCdl5nipsMNF"
        b"WWFEHCOZ3/Qk02Fu7PdIPcFa4p00m/YscdPkUY8oQUitza2H4BPn06GuzI29nnXg5tbjnrpMqgztGt4CG6fPQXMBLBA50PwqAfZQc/JdPfD60PM8"
        b"MZ1PATQDtBiWYKqTwnUF76/89QPjUoK1G2nGGAZ79L1AdTAGkDhQIZlAMd5072ycTLN8OYgIQn8oUojNMMUzBiRRkwu3qS1cM0x82N4AQUogaeDj"
        b"xvqg7X8J3YQY9NWt9aE7R7E3CPWXv/h38efcDMifr0BZwdVsQiuHxDtwbY+NKOIakOoxh35IDgIaTtNwfoaa44pB/EmB1uHhIT0eMDZqIZSAMzug"
        b"Shh8oLfREHyMMCFXU7zwWdIAId7ycDxBdwH7AGTQ8QnojjY5iJ2+g3md0KTDa3IQPcXd9dA98gjVirkLIV3IDyPD6eC9QYqb8QeBKgBrmKi4IQpZ"
        b"Gz29JVMAi4CZpPYKBAcyjBYH7WgGbjSY8yobzorcv4apHKkBzgivVwMFRjRY3dDJwO8kzopRPk91HQZ/2g2ironD32FWJNWSJmyCJEzjXVDOmMYK"
        b"ko4CcNu8hDLOyBdJAhypHmU16S4HnpTY8tGGTQmZ3GEr+uCE+XSWINYdcMoIJSprap2Po57BiCZfxtxjTCjhKXQK07OhW2JUhXIsEPCD02FNYPOO"
        b"rGgP0gBmog3TgMDZ5lmIRYjhUI1YIursz5oxVAv+kFzHmDb9BojZ1CmPn7E+xd4qRD72XfeXSZHVAMRYJKIDjOmT9KWoViJSb17vcAewDN+DewU1"
        b"KSF0Y1UxnERlwfFwCMhEfa1BA48OD6d5D6Q2YE8RkB1qxk9egnHFtSKRi+JcF+fA46deqGAF75ozHoh0KJ4KerISBEDKbcrIB2jFueuyiMRf4a/b"
        b"O3OY9O/rbpvZL71yT44Rd6LFmR7ifYsM85WYZph9N3qUmUHt2kapszQ7XvWGvtrqaEEaF7T94rBMlwbCiHrscBjQlEndcFw9AsSE2sTQReJRwNQz"
        b"2uroFrGXnNp5wxoFwsYz6kkaCVqtfFDHccmh6jRwOCNBUyGTMaJAI9vgUd/a0fvX2N3q/jXRX0meK7U6DMZ8pE1infU2VifahOdg7GrN3pv36BrR"
        b"lwYtAqgYsADc6bKcV6TZ9eDAGxbxe1uyBZuDustgCI1wMjRDs5bY7EN0h3G2RiOCycmmWzjkez9sDAFc7PY7PeNnQ8Kubkj+79gL8JESmFrSDJLQ"
        b"S8kO1aWLVhcJO8Okwc3FZq1nZzQ2WX1e6cV6qtCZY2K2IDnx9ZKwHWrZr8Vhd/dmbMbNk8UYGlvaNJK2yYCEJ4YbMZjmXjogAWpRCDaSIZnZy6LI"
        b"aAD7JfO82ZyyaU7jH7BRYL3n9ANmTpZm6xc9XapBnc1eFdrVF5SWAGA4Jki8VP96ipmyJptSclch5KKxfvXjjyB/P801yG8tu0rg3Zjhe/u/xdyM"
        b"n+cAetNNq2FMOu/mslH3LEQOmB+BHBP5cPLqOeCAsgBZF/tfado/Dne++ri7/bvj7ZfJ9vjT9f5qB+DaRF+pw6eqa6MYsEStXwEVaBPXeQYU9gBI"
        b"7D2OIgoSuXdmFcA0kKMPWdE8Oa6qZBnSoMTzUGtkVZhrQB7QePcA/vxe+Y3gzoMHEZP7mH2CRvx0JMM5bsLMj02pIRnsDT4517funr3FI2wZ2BAh"
        b"sD6ni9s+eIN5emQgema+m4YsSZJ6E//B+TLCBhmPXBE/a85mPdxHkSeN7lgHTnqR9NN+YiLkyOokmFsF20ib6gOztT8AnEYQqWN/nzcb1/b3wWY+"
        b"p8IBbwOZlYEmR5v7FWr8WJNJxQRCDzOhZuuSM21T0LdsxinVh7xCuINBO6A0/iyXTCrrNFaGfH34NahDmsomDlVJEOLM0pQp4a/PJQWWDKpMeurZ"
        b"vwGYef7dh7d/oDTr7/b31a/Vw4MN/WnKZ7QcIbsoI7Gb4sLygkKKan8oDrZLcomGk1z14NAbjfXBNEoUYKMgrBtvkmYST7MidK/0WhTVtspYx7ze"
        b"P3Pvn6F3Iml7/4x6Q7c+fka96dJlUSv1QH3+JIRxijBsqhNhgsjkMAi4Zw8oQUsj17jFEXJ+DZal1pJZvhbYIjUzFP4OeC0HKKcDswtaIjan2gOO"
        b"YvpqMIPRNmMVfFUHKrj/L8GAFpslVtRolmnaH5GfECqVqRRKWJnZrKxpl9VwqMNlNWIQa7/qJqMcK2WOmnKajaAR7yW/lTIf9FZZcVnmlwiFvqch"
        b"oUotKc9Qqd9xehuUGJV1Kbl0WxxTo7AvsOqFm1OqGrcqJMs+SmaxeucS4xxqyVwlk779DcPOelRlM5gf7f5iBt9oxPHJt3+0GgEDMhlnZDhzZ0o2"
        b"xMZMu493dy2U4BmLhqZVOfP48zXXcE1hMH2z4YK+d5xVuAvw7dsPxN9np9/QRqaMHhqk2XisEXjly0h2pxqzwUMZAtp4lBk5SAFUsMZjqCnbDVI3"
        b"59SKTPSHk1egOqfPT159j9n1AQ/y8P7eAVibbNxsLSY4vY9q+zUIFT8N1KcDlZao4VlxcXifAhi8dC0iDNeGcP9iS+DMfWoAq7/z60iZXvDewYHy"
        b"7oRpVhHzHKkd00zXyWgrReFC7kFbYtD2SH2VeGPbf7qT6ssdysbAILjNWH31etbdiIZKBB8/erTVTGdAWNbYtI/hbvwj/eOZ6Stg/G93t8Ajrmud"
        b"+ovRru0UIkUgMZ1tDOqWl77pfInEtUBeTrCSJbiPAw46GmLmnVRTHrkpQ7cQIk3dswMzjQOwUbgPgoaq6/nWOBt0JNAZlf6AluoY9DPksGsdVA1h"
        b"Uodtz+GBHq6ygwYfP93oIR4/avsHp5uRvB/P5vUkxIaMrrIetvQb+sDjY7CNWwi+5PfUWo2axJCAA7iHT35Ee/t2I2CKFEwsWJlrE4iuCGDzzhJb"
        b"sdrWbWB2VLaYyOhXnMkZarDquB891Rw1JKaQgnrvylBi/6+zugnhLxq0Vp43JI8ZZzV7TtvkSMklhMEfP0Xk0OJpMgs1ollBe5oxnsnEHIEg4dT6"
        b"imbXl8wnUNBCAJ7CTJiGVr/6ldIx7bH4XCTPcgMTORkFjl7XYhl7aNdntOFfotvRSdPJhKnGDYETomNm6TICvmBikcwhBBzv3sY8sWy8DD/a3MHR"
        b"EU3rkyesBe8Lfby29PpeS7VyIizbSAi6OtYlIiS93jOzqAes8nundA4MNaLeWdB1G0bDbRZ7cEBuX7vFaykpS7yysWHGkViqsTiwqqUGclGCZR/N"
        b"uXoK4uMEFYLEdwCB2YDrlrAaa+Cq0RAftKq7qK5AwIMr+eIMqiPvKtv6Hi3sStwolZTV+px20TGtmyIMDkz9nV9h1buhdowcZet+X+7LZoMUEm3u"
        b"mNiyt1CufdnhnLoARNNAdgU940bYl0FqcsU5cpzTK8AtV+/GtHHIBrN9ux+07BWSeQrmEPSucYuNdx+ovQi0Du+a1R78vPPLX//GhVqDnweCkbB6"
        b"Zn3TG7extdvI3tx+t8yA30DufZZTLNtMGD+6mJBKXslC/OyiP2yCHMGHJsFK98Aa4D0Q/aRqaqyrDYOfd7z9gsH9a2y42rl/zQ1pvvvRauAxhcmu"
        b"Nr0SvooAorWtKy91beiKqXrG23tmgxecJTZuh8UUx78b4oaSFxU3EH/5Ycplks+1sSz0inN6diTcCFghFlZeQh6W1AFaWb7ZV9eccAULiPnJ61Zy"
        b"duWnXWwOjRC6bG9weTHmaqRuHLMxsVTWsi4nVB6LuJqqs3irgcViQHfCaNCTTSK+nRUZIlkGrabSxRXGgFmfaUGsmATiIuk5bsuOc8BjA+cagXBC"
        b"vDL43m6FPH/9CgufLqA1+OHVQM1KwP6wEHhsgRQeTG0BHgLmxGLOgx3sDEBe9SBWpyXv9CyS/IKxOjNXnVfJbNKjpIHzMJRuwK1h9DI0Ew/i4zwl"
        b"AiPVwlp0qiWkcJ59OoU4xH9bZh5IyXjQlxBgKIXixGxbKm62Szt0j0zX97QIVYI1e3qG2qYe+faI+X1oxOipzdN4cuW8ty/H1ACNyN8pkZ6ZGyPP"
        b"sLBl5e79NNekBOAr6Z0+DxGngBXrENjlfbBo7DJlDlgOydH9qW64fILdSEjUTEgPQ7wXUp/kMPE3/wL33k4YSN/SHyjQIY8rpsgmjNzWyT2eGGh9"
        b"a/b3/NljLIF+ZZLUhmtwi0k/5WWJqAoU4lHNpKl9kqbS3stD8AA/gjsGqAqxxieECrwkscAEeclMiQdKoAVHxWcocPL4urdu9LO1bMgw5hC95Agq"
        b"Yce8YIbYtUIadpV4huBqFCw6vIOY1agdnx8QpZL9RUJJQ1Sr87mua9tXmzWcFzHTcvMiZUHG2jtlAU6la35GoIUHMfychpGbLnL3kz9bdxckwXvl"
        b"4E5j/BKfI+EmQbQ7sFJIky/2Mqtfml/Lb16j2+zq1ldxfDm6ZQyr9d08xvaeigkaZcRrlM3hXos9jK+wW82cygdHgbU1dV1WB6aMkGynVB5g+oCr"
        b"WiHcXEL0F5aVA5qe2QaciY7HWMuIz0jQLgqmGqjpZQYGRPY4kiZ23hu7ZTuKVTUYU3n+25XDQIOjmEu8TLsD53stknCPPBAiOyVqlGOJoHc6ACvK"
        b"NE4G664ZN8E8wjMphh5dGTG9nYt8lMNwUnywrTPNaj6dk2ANuhAz4+QNFo/1jrd0nkIYTHxLM4hZmnwZt0yp21TFHRLPKzm+8nRMvhU9L1ucdwVt"
        b"u3q3Saq4IuWA70jysHVPts7a92Rn29x1NKXIotWaJesQ2VBruQfTa9bvQRCA0MPcdERx2+5U/8TZCDejU/ZVXms6hoAHACi5jrV29swVrlNPdh4y"
        b"jFERqzAeIESGtRoOChhqXE9CB0/kLIepmDLRHG26xx6vCYZ71fl4bARMAqVoJ1RtBtETnoQrc3iTTtztlOOdZIeN7qq1cIi88RwLH1qDeCs8gxkg"
        b"yENpxdwANsMJfA9NQ7jpvy4jPtw8UuOcLsNzSyb0Q29htQb8WOn0XYExJXRhef2ea+ps9EruQuKwWoVmq3oC668rcFtUnW1LeGm/EdejZ+iZPWDZ"
        b"D6UMpK1SdgeiZBW51rdUFByLmlxBYJEsijCpl8UIfiKLjOshl39w4PsiiRAlcjxsBZzJIsmadvDs+Sg+OcB1M7S1a42glgHnZTnrO18sx3Tw3A+O"
        b"uaqySxk0LZcNX5yrs8MiN8RnsHhQRlt0aFdjzY213jXnnfy3+V77fWNfQyoMiVoD4mMgWHKXNeiX5NQVFimX6bJvgnB+07q5gH4HnqN13pxWS8hG"
        b"bVe/ki2bLeLzM44GwJ4Dnp8LTyuj5pQEIF2v1XnpCuPRAyF/RRLyEiLAM2fiPdN2hMzQXCzcZfLa6rjZWjTetDXD5lMo70Cn0KjRL3nymqoQQjo/"
        b"QhUJEZshe5a8LCgykdiRw6DhHCL/2hQy0ISZmld5SrLfXzdyLiAEVb7MynkttlEmIgEkMqtlAXyP+A+xS/wLhfBr/sUBF6/9ulfp8iiudZcH6fI0"
        b"XV5F8kdU4n2oHjzwvczBly0J5sb90tM28XVtljQVK59fNyucviZA5/PHqUs73UBWzPTYVN0ImWeFQZM/K5PXsUP02eWTavO8s+K2bwZx5GqSJQHm"
        b"F+PeNKcOtadxu47tYFX3P9mwo0rUvn+iT6J6V/Xsan+2fIuP6yF19z0us4YbplbcDast3V4JP/t0uybuiMv6cYaebSMhATHJi4VswXd/vT7ctQJv"
        b"qc+4xh4L2WGxfAq5nEBr3eazAP31MwGmwWptik7xKIupbvwn5a9UGsZlwpjZcUapQiq4Vb/JQcIxXArXgWOu20pNEtmSlNsEqO0vjik4TAnN9e1m"
        b"BMokVfNJ/m3tyD+iemMBCUp5vkISLGzN/DSsw2i0unj0hKJDPihp8QLlNhhn+UrIZEnNNoGWSV3ICcv1vZne+ibLDVs43qaLDwzzBOKxibX0a+zj"
        b"lwHZLvgbATrtc5mx4aQK/U0h3gcXtsr5QWYkjy3nja6lX9Z7j+4cxZtc+X+YMtE2+zh07dxNFxtubW9Zs84zkwKeg1jLdyICNOb4FYONjUyKV/qt"
        b"AK5HWLa/mSpvS/MPVD6QeDLNB/H79gsSdNDFfUPigFHgxkcoWHmTIcQ57Y/H2Bf8b3GYzvFgqsthU/dy+oMsPIyBkrAbY6DKmEXGA2Fi3Ct1g3o3"
        b"1FhST2g45DddFVWGX9TAqBk9t3/wBoOuS6EHeIm/CEJnewspby5l7qSuXPsxJDB+wQWJpnTHzNSNDyMZWM2aoI89kkuVmPYw5aKssCYW2dNSV0+0"
        b"WxH3PTnxQSmr9QfWedpNF7+JbySqZAFWwsX41ytKjVyv/EaLpGAb/hGax8TtHr4JHnh41P6NHllufdrYe8F9Z4bzkU+ezsceyuHusPUIMyKH0r9J"
        b"EB/RC0AcAqcaLbw8rtEyLvBGHWccoCww0ygBBN7EGsSUc2uLKMK0uIN+ZiMduzza6KOOWUCi6Cg2UuvhzDY0P8Wwjb9+QPXVFqIz5DPx1frSMp5s"
        b"Gy0yaZ6vc7FT68MIITnJDMQBO0QqfYlV6gxPPhkUkyyx9H6pkpwQWryOkthObIRktiMblflgDvdF3RmgiVQNA+/4lImMKHCx2yKpCkp9Os/rz3m1"
        b"6Rvt4HqeWzP1agKDfUQgXtOzyBasO0i64e19dE3sdafF7XcsyDHZz02YAnwuvOfgPEmlwr52pDzgiFUgVCJNoVQTQ9CGZR/YC56UTugwduvIEmcG"
        b"HTHv1BJVvRubIr3yJzJgcHWRzAC3NrEXXHQczlkLMdonZbpSCHIQ5QuBRzs034g2VHsIfqDgoo5VC1vPwD2hnbjt+FG/jTvNaaS+GbRNdbdOJ/lz"
        b"x15i/pSK5DjoQI3PkA39eGuq5K1+3HKApa+4i83TLLdmN24PXDbRNANerLuUM6p0vET2MzP+gkWlO8K8dQbwoR+T42lJplcT1mszvr3/sZ4Xq6zw"
        b"eHWyt9SbdUgUHayKMbIhj7cb0d71gvYXXyD34GndpMBI9AGDekLVbrDa96/5tdUgWg9yO0MWp3cviIEMl3jn0p4rqfijbGj3+HRd3+e/3fN2tBAi"
        b"seFCeynmGBDeJUExOWViFJhT+rjFb47TrNttk0ARu0cLxyUMHRmNrRuk+LQlwcx+I5D1nPYlnEiua/Q/qxN0bKt9xEj1109A3U1bVuh76NuH1/7C"
        b"dqVrukI+z53L+agvf+oIq5q+8C0jpVxmtNvzo6De89yw7xNdGt1zhS0vaBOuHd6bj4K1nXd7fbNiXAZrAQKDmRNK9bUyjQB/ZmGDX6YDqN3jbwlE"
        b"7cIV/qQQxK3456wARA3X54D/fhPFuGFZn2FMhcdCZB1iIJqnYZpd4h5o9mcd/jaKK07Qhg9jeG2IlVjYU+crfj8o+WdEY29PftGboZz2j+RNGn/k"
        b"5jxMKvN5g82JZDYg5NhrG1oHUTwJH+23e59dhXuPeLJP1icbD8sKuHk2DPfstRka//zi5CizU+tpNizhuZmKyZo75qDNMdDbA3fgKnMq28ytKd3s"
        b"ag8upllxtgh3MfMA4WnSrDF2v5OxnnsXqn6m7ghrv7wbK/W//6PkDh05w8OabqiOWsdkJJ/npuP3ZwQ0qDzgasa4QddTwS+QO6VGv/z1b0QOQzaE"
        b"2rcPlGwvly3cvSMIFqnCX0zNWnftNb7nqfMa0faS3v299mBMjZPPQqczYFGc0rhwxTdhznppVLD1yIZ8X7st2DCNfQ9ec/CguGZQshmugxUWQ3oE"
        b"O1K9bYJ+g1bc52dkj5T7Lp/vX9e0YwLaYQTW0N8MhKgiE8+CTcpF4PhmB2QLDV3x4I0mB18KOkaxbmU+z2v0Ae4GGqPHYJrCvd1OAzNNrkDZHz3e"
        b"7TaXbb0XGaGDYHY+dnVbqU1J+B36ZdI3ZNeiG6qc78QY7P0fZsyTWxjjzfzR3W3vXVibZtM1xq4b5OA9QE2TG3MfmEVhoi+ubn5eFuNE/qZhRh8o"
        b"1u5gPq0DfbUqvmGgX/SaW7ebdj42Id+CVW1Dbw17O7d101utVnyEv92ulVLcmA+VSDjlxVc7ZIa+SBzFsDaPdtdMI7PLfQ9it9tCcrMa1ZgvfcPo"
        b"PcRc0p11XN6zIyMR3e9csVmDsntXtBOcGE1r0apgvpTswuwcZ6x7KqOtEx/7DFqDpGbb968ziKLiWY7aA4vGf5oQNGU2xP8b/AamZzSv6rI6m5VZ"
        b"C/bBKCaYCTFZNgB5Dd8Bg1AWZ7RNEN6wp9OxE7CxtfNPoxx+zWXyb/T2JsEf3eaGDUZklt2ydPy1qnb3uNfii9i4LJtNmztNRpgzpS9ihtER9JU0"
        b"eF6eo3l4WtaBn2PFHUp8B8KvX/7jv08p7OKaEgzKWw9P3MOT4OBuMBkHSTh5/8mNOBn53A2Um5uB8m3cQ+P6JSDN9wGR1isK0QbR3V+pVhLN3fYS"
        b"Qq47hSqd6rpmXTk/2GlYA/ts3Sx6xgiDuHB959HbrbalV8deFSHIO34hUzZ3pBoY883+59OxdJ7KNjmtBKOqba4DSxSp2hR9UU5lc2WJx1mLkXbV"
        b"I/IREjo+xN+EocI6Cncj3lVaSM7DoUZbqBe1w3y/gM/PKtpvQOgbCxz9bbx1LIsAHl+O18va7M0eP5fylo0CBFsq6W3cyAvRejGl3PfT4VIUt/5J"
        b"ay5gc0WEPflw6VKZr1jb7/tR6ZuhZT4f3fehbsQfWG59fxpfv+nb07Gh9l3rU9dZ7b7HvfHN6/hOXjDgHMDZGBjlwznjUNB4mm82nE2yNEVJYeeB"
        b"m3r8CUCrfGI/9sLbTYm56T4i2LIxDy0976PhoVcOaZ97HxEPWx8Rty1u+JD4DVWYZsPo5tfbn67/B4mYz5ffQMClr744jr+bkGfyOAnT+YRDza5H"
        b"1hNG5rzU/wHEN9Hp"
    ),
    'mods/editor-green/mod.json': (
        b"eNqrVlAqyElMTlWyUlDKy89LVdJRUCrJLMkBC7imZJbkFykp1HIBAOpYC5E="
    ),
    'mods/editor-green/index.js': (
        b"eNqNjsFOAzEMRO/7FaOedlE3EYgTVXvhzokfCBtDXWXtKs5CK9R/J1nBHR8seTx6M97jRSOhf3h0lwF5EUNA5ExT0XzFMUikiKIYx0JWEAwqhFnj"
        b"kmgLU5QjG0hKvnbeI2mIVjVCsxveyLjy58DiTvbULG2khf4iK8s8Ra6B40cmEt9crxXBEvmT4xIS3jmRwQqn1FrWEi2EM/RL/km9c+3h5pN1PJ81"
        b"l37j/FrsT98MrkKl7wfsD/i+bUE5a16PDphUTBO5VezXPeyqfs46kZmjC5fnVmGP+113q78fvCJzGw=="
    ),
    'mods/preview-green/main.js': (
        b"eNrVvcl6G1mSJrrnU3iimCkgBICDhlAAQak1UCFlaLoiIyKzJJboBByEhwA4Eu4QyWSwvlr2uvt+X63vpl+gF73vfJN8kmu/mZ3J3UFSyojq6uyu"
        b"EOF+/Ixmdmy2jY3o9SyJRukkidJZlBZ5lJ3MoiI+iv7+b/9vFEfzdFAsF0k7imfRs/2XL6JhNlhOk1kRZQs82/vxO245XMT0XbZY29iIFslsmCyS"
        b"YTRaZNPo6KxI8miUFIMxPcpGo6gYJ9E0HoxTGhl/5/N4kEST9BO1y2bd6FVW0LvjaEydoL9pfBbFeU7DyqfZMFosZ0VKv9OcWg95ekN+iV6ieD6P"
        b"5ovsE42XFmgzy4oedY3O0GiZJ4sbefRTOhtmJ7mdS/IpWZxFPyaLaDBJBx+pz/wE66DP8GVEfSaf0uSkc7xIklk0TIfoOJpk8bAbDeIZfiySPJt8"
        b"4kkuaU8bM5qdfNwb5Rs0qWmaJ3lDtub9+wfvH/fe/0DTyd9/N87y4n13kM1G6fF7Wvtw0aGFvKee8vfByO+ncTrr/pw/+LSzdUcn18S6/rLMCt6T"
        b"kwV9SaufpsPOLKZ9yjM6S/p4Ho3o3IpxXERHNGFqQj2P0tOINgvP0xydjbIJHWCUF/FZTnuR0DnjjM3mp9N5tiiwq7Rp2Yj2uNWNnmHCtKkP3zyP"
        b"ktN5RquMiuS04P4IvHC0kzPuZ5HEw3169RRQh4M7WaRFYp8w4M2wt9E4zsdmK5OUxl+0aSnmGIsFnRCmQk0AOwJpxXiRLY/HUT5OJpOcexpm9Byw"
        b"HdNA42lSpANA+3xC+4jO/rjXs2fcIYSgefL+t6Pj+TLtfCQgQjf84yjOadKLRHchoaM/KrI4GmRTgDmOFXP74550F0XHk+wopok0GSJnGDgA1KOz"
        b"KBmmRbaQw231o7jIjqJhMiDQoaMc45vC9EaHSyeWEwK2oxNaDB1rPo0nk2hOWKofLaKjhACagf8oGcRLzBh90hYkEzqv3PQGiJVpdc3qdxkJcEQ4"
        b"2lhJQ05nmgza0Qw4Qk+H6SIZFPJyQMMDuxwu37ADODQ3hyKQmjNQDhbpnE7FX75MJ28JRkunpjParRtCn2iz58uCIVb6RZ90nAVB91Tb8PkzML3J"
        b"CI33+KfQAPzPIH/zhP9oth50TQfRzs5O1JDneYOmQrNm2nACihQlkzzpRntFXLRNZwSIx4RL2LW8zZMZ0MKT6OeMTtuQJnk0J9JFx0FzOc4EEU/i"
        b"M7v7Zla0wCl9l4PQEe2L5lgCr6hLBxF1XmVvFhnvPv05ez6jvYgHBYGUmVFndwZQGD6WjqJvAbd3b+NMMZcf9p92tu6+2NUzuK/AJBRwHhdj008y"
        b"PUqGQxBSPV9uz5jNC8uJUE+SDlOeTpIPYpCd5o0bhHPLo0kybBmEVXBjwj5M5gkWR8cbL44/Md2i591on0bw9hJwF0cgCnsF/Z6afpp7SfJx4y21"
        b"oO4BwzGhSUbT4B3hL+eg4uPl7GO7tP9MazwUePf8dRcjHPR6P+HVw8nkEdOR+WSJGaI/kFB7RPu2q4/JGWb49NWPna04urXdOSKEY0KqYN/mrWxH"
        b"U76rZLv+mkTNmd0Rn8AVGaY+GINE07rGyWlnHmPv9XB4+/E9HQW9JNTO0yH9KoKp6YWt6zzOPIoYklmQ4x53qqDh9gQNCyFV8xiUHpQAVDYvoq32"
        b"5uYm/o+2NwbQEVzSimJQv29pR+53X7161T26e9six1+TRaYrkXtokpymRDToB5Huj0kyz3ka2YJIV4vRZxa9frVLFyu3AtSbvkBrGKv4k2nbksl0"
        b"Rtsn439LK7zfLaZz3nE5vZwZASb5A4sjBqRBi7hjYXnG8WTUMVvAECVUL8cNIiSgcBttOsvH2XIypEPpRg+jUUyfDXnz9CAwldg8l0lHfNjHSYHu"
        b"0gWIlu2M6HsyGyRmikfZ8Kwvo/J54P7heznBiHnRSUYENEUNjAq5maR5IZusV7tPN71tJhjMmEAvkuCWUHqfEXHA/U5bjf1q8arGTKfkSsuBxnht"
        b"95WvJdp1vmDQ4T7xGMCa/Vs9ukLjY2YpCCf2t+jomcNEp2ArmcY097dbDoUf7+11aA+L8WjJIDHH9839W8R/PJxF3XExnWzgvxvdU/wtp5cRsclB"
        b"RHfzYrHEocV80oZj0X0HYvxIPBb3IkR8kQ7GHZ6GsLRRc0y0hZZIRJ63tA1OmXgb/Jx9xK0FTEVvtGc0WVzuBJ3pMXG1PwGs+QhoUjcc10kkgCDj"
        b"aEFkH+wNMzbEfhOIFzQY+rILePO3/+84ncU9ACm9o4Fz82G0/2z37S6vS6BV72O5M819yTh5MqZlGX41TxSaaSdvYJA8KYRpmi4J27lJATC2U7Ts"
        b"fm7uZisSxGi2tb25+bd/3waFAMvK/BljZxy9efWdO0tDqIRxOooHH4Wvc4ApiAkiTmDumD3iRgVwiK/J5c4wUyO4mmQZmo9EFMmARLgLsIdCRkHS"
        b"87EgPPMigzG48uU02rB/dkyHDLLHWYY7jl8mUel3J2cQoMfTdLDI8mxE2Dg8xoOjRfwpMV2howmIIJ3x+uNnb1+/3P3w5uH+MwKHRV60BLsVzAhn"
        b"c8PdjYjbG4MrYlgGf8ki0cciIQLXGQoLEZKxRcL8MG11dHczomOi2ydbFsJKmh9EgwHA6MycCEbo0e8f3r7Ang3oSDuJsBEgRH/cE/KNO01mx8we"
        b"xhmgrXYW/ROLhtGDKF8uPkGoI9in1hjUARHGs3BDZAO8GYO5cOQeqprZ0ZN0Tqs8AxE+M7ig0h3kSohqfWVh9C0LH0RzAWfmGiBsEI6Y+p3TTQJw"
        b"L7wBLZM7I+ZnXoAdmiWTbmlWOW0A0dccxO7pEuS67U6BSYahBPnZrIhPCcwn2SIX8Keuu/mnY8YkwUZ/B5geGOxAk0G8WKQ0FC+HxdO//c9hSuzj"
        b"0bIogOfKSApTnS3p5Bj1QBTPogzkXCjhMXCb4J+nZa4Y2hcQ7RP0INKy3Rk8x94M5fK063vK8hydZM+KjCwX5sqMHSezhGgnTyJZCIpi3jQknQ31"
        b"dJTQ5broiFyYj9N5blkcdAbaR4DMhzDUXcFATBib+7dblcvkm15AU/Iim0PnkEywhEn6MYHMAr6QGFS04PuCrwjqUkXeCRhvwMfISKEgFXTI8Rw0"
        b"sFDQevr6xYvXP33Yf/74+yq1ssyKJVd64uCWiK8l3OywlBA1fYgTCGoBcbgBqAA1UShuyZ4I89JmjomvWdCu5WIBDMIdSoJj9DYBvSCAMbBBdHCQ"
        b"5HaCop6BxgIXxDCBbKAklL5h5KLbapnSDDKA5iSxF9JJLABPXzDRT3Ji/pbxJP1rzG0TKyBAjKNDMZxG7K495bCUDeJNHU3iY4YgxkwCBaHZrAAQ"
        b"tmseT4ERBFrpiPjGIqWZg6STFP9R5s5sgLtsuLvBOMvBv0EgZ4mZum/ibor+9/+KvpF/bm9vEtxBfcTXFZ7gX8AeXeVERiH9LJj6McoQw5sMm41A"
        b"GdM14zZaqlsBv0j4D7CVw2eeayiXoLlreYpWiiCUP0roa4bLoRHDPBLAFx6JUp+O27JaoQvApOivGV1DQ2gwooc/L3Fbe0z1CGzskO9r4tINYVvO"
        b"CUYmCS1yq7eFs+JZxwDGCcsY9l74+3/9bxs36ewnH7nNZvfO3//tf2zrTSaXlqj+RDKp9sQXjqM6GBYioZUFoVrgYyYJj1WEBrd/IiJPU91l5QBv"
        b"bcyiXYf1SNh1wXkleMxFCpE1JNdQYOkCAjtYHOJFj5e0hRvaKpsDopQyE9sm9BJsrpI8qH+kYz40jIPdN/winQdfIjytl/Hi4xDaB5ZioZJi/ljA"
        b"FPDOe3S0TCeFoCLhjshhiyVxsik4zZ+J0xalCE0qTyb0EyCP6Q2y+ZneFSfZ4qMIS0BddCaHDjRy2wSEMiwXDQwqDX6TlpkTb8JXec8eRXEG4V0Y"
        b"JxmXfrIsoJBmhCIwa+aYnmUndDDMseYM85D/92/TRjuKL3feGQ+ProaegMB0nxieZqvllHBW+8lN46PujPb5xnmDOmj0QvxrtOk3UftG77wBEkPv"
        b"N+KjfANL20inx9357LhxcXHjt+m43chm9GKYfOooP69jye2UMC9W+KpKnEISE2skTBWzt7lV0x2OB6xpO6RTHoJjoubQ1dzjOwVkZSCaXaKc96KX"
        b"6SPeWyPAz4iYFlYRSrB3e+MWhAVR0kR3o5ePfLH1hCVWZvGFU5MLj6hfN9qFbIqZiFIr+tdtK/dL782CiHjUGUQ3WT5Af7+wVIJng2w5K0Q8nC8Y"
        b"OyCtM5mTqZ4oQ0jbT1c0dceCSxYdynv01jnZPGwre/Ro78kG7e/rPep5kSwJAYDHhvzrHsZWATpU5hk6z6bAM9PdWhWpTBM6BcPmSq9GPmMlyyxJ"
        b"aBMO8/FhX9gwPVfo7O1iWE0Mk4Fl3gWZU5bFlE2HKE93Guum6SPmKyHtpqIu7wXa8aboj85xWV+0LCOYFqLvgvJLVk8H3DY3M1/YABWr7pWbZliv"
        b"COp60Co3klhiaCu+JVh7RpfL/Y1hXMQbAXpsgBE5g/7hDF+LEqxZp/hq8z3QMnr9ttJyvsaE1Wkb00Lir8Fe6AtWcwkxZoVZkWVtp9mWngzzaYRD"
        b"UXQyKWM9BFM6XH0z4cSGVrMt9xczCrx+c/UJLwtoRytjwIqPidz3LUM3VOUesW3SgqSd54y2h7xnh3yTysV7CFMOPfGmLsqhJUt9/Fa5s9zsSDc6"
        b"5PU0W4fK2OA+SYZGuO+MIYPSRzG0v7xMuZVFn8McPzc9yrPJsmAUZ/h2DAibFJaAfuJPwCAJW74R3aG/Xz5qMyOXFyKoGmhxs6LWk1yl14ERIY5T"
        b"mDqM6Aa6jwtVr57D7Aho8YF4k0PfnhOwDZhVvMiNFdFykCAx0MS8efVd9PzZk7ft6LvnTyHq/vHN7nfR3uunM+UziPn6KTl6E/345t4G/d8L/OdP"
        b"bcY14vmIho+T9HhcbADMHmWnrYpiQrabORbemhHwm+ZP4hJN8htoOe7eJnKYnRqRUdkqKP6gKSXWSsxmMe8JJCx3T8fRrU2rKJmPMwyAhQ5JLCeg"
        b"Z9ZoxrQndmNhh4U66Tao8GUuFG+r6Kyif93avhd9nz5qW7ooYjw3iwNNu5IGcxS+TlAkIUA8g8s4LeySWG0LPoP7gPoHd8dDZfx0vappOkqsTh8/"
        b"Get6hu1jSRPI+XEG7skdAficPBEpIg7k1uSU7Xciu575/GQ+pj4MoD6O5yLRqh4gr1G71upby3oA0TfOkkkv2uaL1FkY7myaBwyizUUyWubmFgJD"
        b"xvsBBQQMFtM0x4VsDKNqEBO7SnKK5rdvQ+dpVLLYa2NdXvpWmLYVpUTgEWuHka48c0flKW47I5gqJKlyWTVV1poN0/bD6EXGak9i/ZWJtQaJ0LpP"
        b"fP0oXoi5cM78oyocJ94tvSDaYE7n++RMLm7RRRZgWgzFsHpox6AK29rqi+6WGLiPiSDpmFBmsCw8A6woPumKyrs/5wS+AFMn6YoyqOyIsFCFq7ln"
        b"iXeIGsw4GwUqCXlqdvG2RMwMPsud91XZTjzCQid4kvvaX4YISx9lDt01sSnTfQ/BgrA2/dTW6+xCVtYwBulG3zX+9GE0SYgIjfVfkXfavtzTduJK"
        b"0BPYLb8r5njbkd77bWP1heh91g5Yk3bIRbStMhCcHt6yJbOtQjMEmWKP/7QTYF6cBmdmD/+LtMEgg/5npnpo5toIEwi9dFvhU0EcDkwaehh8RthZ"
        b"1xdrQpnrPLHKR0IfphcMPV0e+PXM8ujWbshsr1i16/jxGg4cPVWZcLDfbdGZKgfOk2LFOnwrohPgt1z+/3qnewtEJBsxd0nSOmNWNyrz3RPGWqLt"
        b"292v8YFR0LJCIJvCDAR9dHcNThiLQjYzevzsh1ffRzvR9gfqCf8n2/5QKNBRenzsVDWiUjM0TPQSVUYIcgXTPaaLxujIEgXQMtq+IxjPa5aT/Ne7"
        b"X8sSzV4RPkNTXZrr0+cvdj+8eP7y+T5NmIb4Ktra3L6t/8i89w2Lu1CdXgib6gHQZAjrDrtF3osayznG28KRNVrMCkL/Z6nwNfbAkIh2HWH3GRnm"
        b"8VV7xYgfQ76fDWJWxajWu7Tq/d0/7dtVVxYMMNVNY6MiwDQ05wq81lln2x5c8C0mEAeBXK33givYz0k6Tele8U22PJ7QS3AuzlRbWsCbh2/3Pzx+"
        b"9vDtHhYQwtk+Y60wTsQvldgsw2OxgowdhMCKECllvQIdJvazGz1Ni0LvzTFQEKpyMON5wQdm72t9Fju2aBKfEe46vtvjSaU3ZksdV9pz7Kzjc5mV"
        b"ZtyNJ4ACaHY+KVCAkQSlm5dh+dHrP334ifbjG+xE5c0zekNsndsj5bCI4c6twV0UNzgtw5czIeirfhUaFtxVx5lh0MNTefvDq90PQCkcy3ZlGvL+"
        b"0Z/3+T04/q/qoU+QWcA/EI2b+bhtSCjdl8w5En6BkyFGRiEnrnA9eeZQBTqhnOhhTmLdodUrrDebrFq4udVi4Sfa4utqaAXdw2IBC9iN97Mbh9Aj"
        b"QzeV+x4NTf23c7IpPmDgMtjwBYbWKhVaZQK0u//42Ye9x2+fvwEyHs531rf6YgbdWd/ui3ZjZ/3W2ruok0SN9XkjOoh++cUsea12BdLOqUga69wN"
        b"Huksf4nMerAg2fk9wyaIlJnOrIqG5J5XP6gKHefe9pQkrF7ARZcT2z9jjarpgDizeQaDE78RvYvelJ4+WtQdBWtpU2jjVdotbdTe/sP90j6t2hOe"
        b"KJb9+zz6/Z8b0mL7/sYw+bQxW9IEqK20GVGbv0a/n0qbQweB6rpgvAyMst3zc+gxtLFRXpQO+qcsmXeAbyvuBVqKkmOiM+CNFwlYtWSikrjxyzKD"
        b"J0Qm865coQrZZn5sQFPTYb4cEE+Ul7btxfO9um0blrdtcw1rHOHU8Wbjqz5B8VoUveNNWh9pW+qU5rRM6E2+s940O00bzW28TW7xLts2o4g2uraN"
        b"1+XU7/LP9c2nfpfTK7tkleAouvH7/P37wv5ndiNqvF8/H/3TP321cYHDz/GfaWNtSCB/6GikIIBz5TKOhxCWeuJxx0ziUm033rXJSi2+u9piwmJl"
        b"fhOI1BlW0ajzRNGk1XZXH/dzI4J70ci4UYmQowYw7ZUufIIq4qeHywFryQpljmdqn/fdeayfktFZ2e75TmTDn8imuC2NoR+SGZyVAicltbkDZRdx"
        b"Pu5ZjWC8gMzLgzDAy2VJ9ygJfdGIjunM6Pe70S7A7+tNS7ydlMn7W0+7S1D+x9fPX3lQPmQiSsSFSSjxGkRA+9FsZ/32WrqzuSYy4js68bQRdSYF"
        b"/TEj+FaIJ86JHjQd4Gz8Pu/+fvPWEI5mBDfrQ8AKdd7gDloNQNx5tJgKpgw38A4uYQ33a53mwI/6gm1fb/ajCxorJWBupiDZDHnR/bCDtdSyr4yx"
        b"ft/3a3ovEznz7ZPP/JZFn5lgf17X9uAfWPNlHzW6X2GXQQo+Ba3c0MGjxhocZK/o1H1MDXUqa6P0sMwKOZo6jYeJ0Q5YX7W+p+wKHR899S8RYGjg"
        b"2akGDpqzQfkee/n9k+dvPVidfhymdBXPabpb5gZ65NzsBIGJlaVBmPfXe0T1dZm7q0AVJ/aKAq4z4VF1q7JuYJbY4Mu4mYrTKfxiPQ1UCg/feTZh"
        b"CQJK3tIK3r6soFo+TkfF2lE83JF7ZCb3yH9pKE7J8ZCkzGcyawhwDne2GOzX+FDW6cGhL6HjZIznjfGJ27/VUj/SOi+skguWOGBLZ1VnuKp3WFqo"
        b"r5lzE2MzEgvHa2InTlg+lencgBlFiWcuTvZZndtdzwoBNNJH58pm/Bzbvj+WKuemUDdJX4FTlpkzVNIiW6VF4FhFw6hIaiDHuFHbHvGtLG5UqDaO"
        b"BW3RvloTln6nlh35PC3c5aMTFnpdEdC+2/2w//LNBwJ2ApPGBhMCi3DW3OIMKmIZiaFozI0fCC1kmIzi5YSkJPhOEBSLC0wmwgHPFByleT6ORW2+"
        b"mNK6rcvXCPwT3V/q52NGHCzZi9B4FYmKvl3nA5ZnlmXzJElHDni1z6L5qXiI6/my2YxHq9scSGpbNTKSdMXi02YZG0Lfk+b+N+1ob2tbMQJm8cE4"
        b"QzCMhgWMM/DTKWRpOkfuxp6AuKmoS6keA22359jie7WwCoNIylEWL4bRCevLbm9v8irZpyWW8+EJYlVtlqcn3iHA28WFW4FsW3cMPnqG4UINd3Cx"
        b"64ivI0HwEg7I8XSeG2/fGfERsBLJImp39/mT/WeQMt/JbL7Bf2jGB7Xbvfv8u2f73Bq73ua5lls+2X368IcX+x9+fL7705vXb0H8zsW409Mh2wpC"
        b"PXOIFw7gRTPJ8k54NJ7jD6NzP3TqUYs4gmvYDyKYkpnKh+93/wwkW+ErJLNoYCNOsb6Gkz+gRTB/YQqy2ZYu4jSdoAZN9Zmdwmg5E2szK/J/1MGa"
        b"0Oy0onPwUTzHKTy5aHIb/9J8P7zZOuX/rm8gsmTQ3CMUmx3zN9GDB1Gj0erSk2mz1erj0kgI02bawwO326+Y227y83dbBy2378Gb7YNWdBGRmAaG"
        b"Zu3C6YYC4IkyEXNjktRhaS3SxKOUHO4Em7GYL2R7jK3JuiAK++99NqKv5LzsLumob3jQpjqJtaXHtv1Ado64vubvZC3dNH+azojJaHJLEu11V8wX"
        b"2KgJbBlY0o7xPnsH8I34SmzKOZjVjkwTGcoc03E8p69f4rKPj3KdX9SR+bXa3P13YRse0bToc1+YOHr61rane56fIMrJPPvDH8xspF2rFc4efV24"
        b"88c7c34PDebkM1GMZ9bPzadnbbG74UyjeJLhBoZOS6GbHSnEvcr4pLB2zYZhsBKZL0jtXC8hSx2rSMD0ySIBA6oBS9loXYzsuQJyCBMe3WpH2kOZ"
        b"6HT5eavNvRior+lGKVrbXmqVjnRu6OnCxw57AcAAQdACQ3LySbkEj4qx3lCd4oiHYQ/LhXqGsDM8KzjZkMuXLuJqx+xh+wn4BB5RrwK15Fa21Mzk"
        b"Kd0/Cv0eXVF7/Q47ktE85Ww5mE4m0uA9elAiT9IPv+rpNwSO1T5k+g2f7PDbbnC05qH88qiNPW+d5oMSgMhj05n+MuDSozG73W7lwnHndJLZ3RGL"
        b"phfBwOjBPNpRBr+gU1zvuBFW7/DuX5bxJG/GhOYBsD7KMsT9NOMWNsn8OuJfsUxeEFv/5se6F/Jcfph5O0ZGPKANB7PV6pXdn43PbZuZbfYhNk7J"
        b"HiMDf8BsVHixLnKldthwPFRjsIkmZ2lHfYZ7hOUERcI3CsMLVjBbinuA7W7CAUcwwUAVIXrMdpRj8o4XPfKc2UraXc9/mzXenv79KIYAcZIthla9"
        b"WPaoLgteu0/f7u49+/Di4aPdF7jwbXuPtR4mg5RlUI49wV4eAR0IVxMcszMGi5LW6ppkX9ri+KAO5NSLREILKTXuQql1NOf+eeuMmzWzyyyIqinU"
        b"eYGL38UZY303OpzQARwaPlo7si7dJ7F6rjL72edLFkELC7GhkDxyCB7Jfu95eZu58Qc6StOz6sO8Dpw5S4qWc5FxY1fxZMHbPH6iO9tEn23m0bz7"
        b"mlk2uu4qFzdedHmzW6vfs9eavdwbvIONvukbA9Z+ixeX9c3vy30TnWh4JMrNL/odIa3rEj3aybl3/IuYNfVJaxC9Mn1eqJDMUhjQVywhNhTKwCbL"
        b"eHBZ64FSMYCxSAcoaUt0CO8AG3AmMR8bLhw5WvuJ+lfgajlCSOtk6MVDOod/6+1vg7QM/yvSGz5g2MCE6SaDCqCt7kYgniwkQ+2oQFQFECFnb4hY"
        b"NM8V+nfARuRJ2+Hjjm4TXRMkOlwI6EhoT9Q0rSxXhsh/u8U9yz7oJokPd1vGMj/Ec0Lduy/6Xj8CTjW96Bxru/mdLEQ7snL4FX3oL9OJ18eFx2UI"
        b"7dNbACSQNlx16awyx19nfLNB/unVBXso0Xak30nu6iDOQSTsplV0ozecWESVyew2w93PUySmEDm27LlBHOaqo36MDqpnLS/xrT4KzlqIuIxNouaB"
        b"QW/upCUvuvNlPm42woCXRss0tQOEzW0YTcMXnMQ5KLh7/znLpr7egEM11BuB7iAr7pjUC/BY1yimkv4gLwzVlKgNubByjt5oW9NHP2qMUmKj0kqA"
        b"SOlq++fXr19+2NvffcNS+Gb3Tjva7H5N/92i/9/dxh94tl2Wyvm7p+zHwCP1gwnCk0RCkyAe5HqbZ7j92SuI58ZskujiEJtBUERM1EKVh86vsuoy"
        b"yr6LHJsCVV86HGrMkXo88gREmCcm6ChbLgTMTPgH+23Cemf1Tclc0qBUoQ5hN3v0vok/2m627v7BC2a67I4Q9Va+lt+BfjdEUm3U3hVo5a6Jrb6F"
        b"2BiimTugbjobJqevR/KBgcxYWL7OVtiD/u2+fsfy4zSdNb0eJ8nsmA6hg9OW9/FpEzqkIrpJtNGsluTFTbp5Olt05Wy1Wq2DfoWkWHYq5lX3KnFJ"
        b"zKBo6FLbnBIuCA1Crd/7F/FRMpEF+wxyddPpXtTOcS8erp/zchbZcjaUI4Krw2br4veHVqSdQdTqZKOOwJJ0aiA1UHdhrit1FEYHDPXnrFNRSUir"
        b"vHAJlNjcf7yMF0MTqYpucuNvtAII4T3jbQSO/vOhDG+4+bc70WarBkhEfeHpNSrvPNUGHyFNwLW5VLfBzTs8/qWKDQven6HX4L7LWg0+ttU6DT+m"
        b"3ARt+04vvTCEW6IaxbQKMIc1VcKkOXZPVNkZySbsoy1m5sKlAwDDwx9r1peo84meAtjYNR+2n6HaZG/fkYiGM82+BJ58BEhu29xdYC9EYynBKMzt"
        b"DBXkjNYEsRZlV6W3r3/a2/XNYDjPgViNvNU2XMB8JVw+jJSvjZMvRckHMfLOvwFjDqr+DfOd9aa3Sdzmmo4GcC9Yd+bGTc/KdfuOZ3c0ESnhcVth"
        b"XgmCHI9v9GrK9hZCFsWJE07z00xSIxyzsTLNTYg+bUsCw9MiVsYZbNOC3cuUhZHja6n4F5qcjEFUzE0YWiIuXJ4OJhkuTYBLDKGWEM2BBogxCbdE"
        b"9S1p08q+Bix32uxA4kj9w9sXTOHYozu3bnHl1AHWJZuAzo9NkelAomRq1zUnEOQsIIZvkpo0WGHuAjPn/GPKekfNlMXyjaTgKDzZQy1jkyT+xI5g"
        b"1mokgWAGv1Y7rEmuiGxG28zXfJvgxjVzCTy+3vKeEgbZ4AFhlvNxRtj/9ba1WIqsTsuCsVKZZVknNbsFM5CeuQQCQD+qq4OEBSioqCRePQnwWOzB"
        b"1CG7XsCCwL4XJzvrt/vReGf9Tj9aLiY763et8xY1KflvHe2s/ecjB0efRw60oyN0RBfDEYHrRyED/hu76Dtr2HkawmERTOXzYzzu/on/12jZ9l/f"
        b"WjMeD7TVjTVW1nek107H5GvZAfve6QzTHMvvHM+XeEk0pkPgkcF+QNd9pzPLOnwvdBDx8f49TZ6fKfk2GyQ0hF7FEEE4nUInZo+zDpBO8yvo50D4"
        b"DgR8GnyxQ4dMq8DMPqULSDUdAF3naEmnUOxAK2a+E0f+Djhs+uqkvT7GVw6Yd2S9tFACInaP8Y7EYKznA7N9/w9b1pnFvCech2uCcR3hv0cpew0u"
        b"8531B7y1C+wtT3tNnWB4YD5MJerBCcCbSHposGH3ttf0622h/V9vebTfT4Bi9H/mPihTNYlN4XAqR1tTm6/OhU5dkTOlPmGKjPLD2+dOGybU17p1"
        b"0wecpwUdQ9vClkDi+WnfOWBYk7GZyDykmLGuYCcm8xwbW2BzF9MipodIGp73P4nHK7t/LeLjKaccfGAforO/LDElvj6QF0+zv5mY96qcTtv7w2LC"
        b"Qa0Bz25X22zoETRIyOBm3UXCGubmxj9tHLejxu+3bzW8h+8fyNNbTyFml1XaxmtT7nAvDeCdLkk1rIwVfwp1T1lwcom2bLXr6lO8SJlYXZYMr6kh"
        b"HpwJL7fp71S94TrjhHcmwIgd8UbpKW5JVotx0jl0bcDM4JJ4fIjHy+GNQ9O/ixH0E/EN/bVOUiQHnPStcYft/Ozhq7FOSeAYbxYFSjzJXcy2hXyT"
        b"O1BT7+W8pBobdL7LAOHbiYy+8wbOVy3N8tod6Q0+0Rs3iLTeREtzrG5JNs8gICQPToVtjLoCEg+zE9qx6sQQErXHjZqAt2Buh+u7i0W2eMht3ywS"
        b"pBWCfnInurFXZPMba+sQTNbP7fK4hwvQvWYHG9Lch6fYGyBT54XsPf+g7/jpPolm0YskHpE0cm7d5C/W1lPq97uk6Dyn26b86do6pJb1tPsizgvO"
        b"U7hPlPOHYtDdZ/elTnR3e+vWnTvf3L23af639u4x8QMZpzZ8vSy6/FnznZjiDtCXiPg3oxv0/25G5s27SUb/bTbXIXHhv7+HfMz/oylveD9EYK7u"
        b"71N4Lnkb3Baq0TZ5Af5TbPcIWi2X/PH1PJkho2Rzfd5aQ9IKTHJdcp9hAurHwA9aF/1ofeA/loVdqPStn3WIoVkf6Ta3WD3La0azdb4Ld/AeySz1"
        b"k3Z041FynM5uwBy6fkTvXyUnnddit4XP27sDGpg/p3eb9IeY05r0G06z6wMjZq8vpHNZ0lGbvmhjzh36o2UFaGrVoc83MTlmh3hu3P1N+nyhEjI3"
        b"pRGOC2laD1iPwRsvCnq4nz1ikqEYjuE3MQM6gou1CwhPMdyNzzHBJ2mOZMFNerUKnF4Qt6/QRKzLZ4LPMAQfdHAd6Bl60EMLK2KSBRet4BCBq49p"
        b"+4c1CEufc1TWL9HTbIFcGuYQGaoYoj58Fi7TV0sA7HVxE+xu3SnRsK8g0xG6g5U4+MZDfEzJkISat0v7eIv6X3laf8zSmTstzhKBONIvxP7a44MH"
        b"cficHuA5LuLgOeyB9HxWh6vr0zxEsL2znE6ySzThJYnBizNNOmuIAau3mEpvEvqngnAz/HnzpkW7udALbELHgEKT50tktgsyS4R3P1PMuEFHdaPF"
        b"r+DILoi5LoGeO5GHUXC4CHDKo1xA8YeTCSIBmzx+q7svHlvS3TQ3Z69BCMBFcaBV0uSj+dQ8JVHwL4Lu6p8tdAuRCZevD4eAH9SSV7Qqw24TfbV5"
        b"fvvZw8UiPpMprzN9uHoQtL0ODuK/YJhdD1/JbkcdD/qiPWo7KyZnj1VgJNx9y9oQvZCfIpPa5Z/QhF66D4LJYNs6TxJED0kGM12ldBsSRdqQa1DF"
        b"l3BS/1KyCKiXWeK/TOWeWNWRWarMvIR8tC1ETTqv6PpaNTPZNp8GsE7l2jMs7eoqKoCYXLB7uJqI9fsvzfVzHqc7jedN07bVRcRKs9FutC5aMoPg"
        b"VP1DagYAR9eVPR2RFTcPQxFDc2vnPTGPc9j4MbsQQp4w2cS70WE2O+TkBtMk1gBFL0269GXUjRxNGU9O4rO81Q+TuAaJz6tZy11f4tHuiQCgXDaf"
        b"ueSh5izTIug4qcAxy+qJ+/qn3bd7z3ZfsGdLmIOc+HJttPfh6YuH37GRsOESkzeIiS/lJudHYV7yxkG/CkE8Bu180ywtgJz6LO2w8rgJigPEWGQH"
        b"r18dtWnzZyyOQ7DkDAjHi3gq33OLTz0sbEA/zGflRGFwDUNXB+oP5uFCOOKqsdxG2xGpS7OzbchSvG2KU9qZGa6yfyTemHGF/WZXB3CcbW/7ItGR"
        b"WW8ZagRzSXXzeaO9zbXWIbe8qkzlW73dxnsRo+3oHRoetGrXwMEP4SJ8GeI/ZElXiDH1K/SDh3WJbSPqivBgf0o3KzYAkaamT6ahK1f5pcsrsdX1"
        b"y/FiVWk11G7FdEFlg+mW2L7fYP5XMZr1C/LCEmVB/ofXORgODvttT6Z8tdevxI9au/RsxKgTTJkvysswR6wgsBbLnTpRIdY4qKlL7T+yylVsQv1q"
        b"bYSbOTUikNz+oFVrtc2yj52llLuxadO91N/t+rCwqhpLOzTTCCi4m11oPKUphrPyct25wDOXg4jNC7woP5xJUuhZV6pKWjzjWqV2N6efe/vCiybB"
        b"/a82tpW+cjKzAEDY/DTnpLMn7YjmsVxMVqw9sDeZ0/G+V6Q6cYRv3OL+DkoqWxFwJKMli0CmRg8K9EiVnSJTzWhdOR1PyTqfw26K/I+Sa9DP/Ggi"
        b"1axHFQbrSMmkBfvnEB+kNvG7tz+Y1Dlbm99sb0dfRbf6JFTZULJbHc6Lc7zIlnP1vUfeFHBU0r14jaAQE0hkFTllObL0Ji9bthmOFrCMECI1rHMF"
        b"HqoAmsKngYU4QU08ubnjZhz6W0Bsh0gJ65OIWtbnx37RDvqLOlHaUl8LO/bPMvbPNDb3aMf+GSIwP3r38wE1koPuwgr1mJ4+piXK4t7RLKOfD7Rj"
        b"LJAmjaNtSofCrTdkZM87g1oaYLG1awRIuEqR6Cg0oToSEZTK30g6shovrmUx2ro7SSoxUrL12K4f0llxT/YMjcz2fBVtt1adi9eOHjjtgJ4FIiTQ"
        b"YqA787Bopm5D3gHIUmziIPpDtH3nTukN7d+WvL1//350b8U+1WjjazjIqhFGAdFsi7YTRHU48fDFm2cPH+2yi9/DR4+f7D797tnzP37/4uWr12/+"
        b"n7d7+z/8+NOf/vzP8dFgmIyOx+nPHyfTWTb/yyIvlp9OTs/+urm1fev2nbtf3/vm5oYVJNDxjw9f/MCZaJpEaXfuewci5mJ4bq7adX9i4e7zt+/8"
        b"9+/SA+xh6l013IjW2Wq2As/9zNro4/yjy0WnhZQQt4QMykJsYFWBr85PYxIrpaydeP+kx7OMyxPEljw4S15ifElAlvrWH98GZMIhEcJyFXplenJm"
        b"8KatgDHc6ww2yst+CcTfWbeueADI3CQyAFcibOuKjYar6GroRmQhtaAddo5aAwlKaewgfx70zO7Vxvt8o4tkbtSIBHRjru97XWoMkAcg7wZjr3cX"
        b"IwR3mBES+bY4oeUJIzArGpoNdpjgnWoossmCm/jn22+ju63oFxlK3vIuEHG66wbiR/d3onusL8ePDv1g1wrx+uW+gJZ42RL0bUmKhQvfuz+gKvS1"
        b"vQgZilw0t1Y5lJpoHONRyWPse72wy0tVlLK6wwp4SG2/EECcJe7dvzzs/HPc+etmh9B054Dtcs7vWV0MecZ8uGbARggQRylGQLMmD9fyj7aWzNIX"
        b"ht8s3T/+3WcbKRCCQDLZxJsa0uoTyOA4KkhkpllDRmnWg7gQ9SUktCuvDDSiHUUSmGZzxtFcRNZmRMSPdPrtaFNuO8bBIkA8G1fHcX86IIMbR6yy"
        b"MBoXXDIQoIoHdlPqL0/hj954ORWlYpkTCGbiWKWZjvIaAyqwCO1fj6rmUzzo5vNJWhD8vH+/cbDR6o5Y/9rUYLVWd57Nm+w3g8a120xwGHSukITA"
        b"iZ3K8I6iDbNC33cRFvNcnaIb3cAHH63us9cyt8wnKZ0NHtLF2uoW2QvILY9j1r72mPtyjPxH9vuLTQozSSlUIBv1GSadzDishONbTebmQ5P7N9rf"
        b"krDCXOrkBL7rdNz96DD/dMzNjS8nhrPGecmszM4Gch1NJOMgB8fQx0hnaIOvpstJkXY4pbYJ9++X1X22HozNf1vyJHv+EoGru3+SOPwGJ7yPGj/P"
        b"9Z+E/z1OR/jnJDmaN8qhAIjxc99jgmhK/+IfLtFVqwDEsmvOX6w7HmwYUsQvOMz003HDi6qiX6aJnUk3nQ0myyHhL4ida8yTMa3dwlc156P1Q7Ya"
        b"XDciAJYpV6aL5RS1hALnJiZOwsVjlCKfbFZlW3nFlQAjwhYd8jiHUvCIHRklbzpH7PYYcjgvU1o6WVPwhgtaIUOizeNylBQniOIp1VySmjTionKy"
        b"unaZwLL1gj1noc8EPBFlMjE8vKBsGJ8hQ8tJJqApTB2SvQ7zMH99fFSqCuVNr3rF8U5DBYGtRr58FrjrAn5McBcahoFdcqI2mIrAXeTwxkEQtkUw"
        b"VdOGwFnqkIStGah6LvD4GFF67xpmJfwdO1t630e9couw53LUlzBwF7VhF7nGXbC7N0zR4CVReYr3ODs+FlfiGLU6OmFVKVtU+AShfAi819JbUiZq"
        b"wjkwUNUt5zS2uIMEwJDcWDaZ82SU6mZtBNWyZI57d+T6qT9XifNI6VgZj3Z0V8PjTEuHac7F7pJ8a2gErAUoT8JnPmNrwXP5MwzRM4dgu2m4pQRN"
        b"5wHsNBS1wt7kFK+YkR4CT0l2qlF/7OmwfOw+upsrylZ9sekv1XTBtL/nVf2y6OcqXEpdXrls+Hu49U34IpISEc3VlcFa1cNkwoUGr7IiuR5xl1c8"
        b"SX5Hu3QYR931c/r7gld4iI3SxdpwwZm7i30SfWjKha2fo8sLpbxSUpk3RbL1KvDkUiwAtJBj1UEJ+xytLJHYYMdxL6/ehEP/NvCLxyGNUY8LRPrZ"
        b"8Nmn1Et2ZM5SEU+roWtoNdfAFJJi6nVwwUhXuExqmAN9lXwjo6xfdJKzVhu3dT6dkzRPLqmu160xNSmK8Jme2/6taWYVHcYti5cGbc0R7ZkOXVZO"
        b"bFNenHFOJM0Uz9vVtbOUDGFp4aWl1/sIhvZzndRFu7Qvh33P8UEb/SrzCXeN1QO27mEmMW9Ye+7Cd8KJHpYklMYXzYIT3pU2o5zxXhIqMPxkM69Q"
        b"VPA8ClPg+0BtxlKIPjFVblxKrnaotMYhxUFmMXfpa5oK+CNLRJWfHMwoBnIJ0vQGafviL5Qp2t8iqUuMdLwKVDV3RilxlHnwLIBeAx0P7UJVHcRT"
        b"jfOVMMgplcCj2WpRtBVEeFIW/YguYRIXf/v39XMZ/qLEHbrn81OMmRb9a+9TQI2EtoMXyz4mM1M4TRPMMHcgafzZe53/NnetqZSoE7MVdqbxnMsS"
        b"BtXcUaKVeZDU1nnP25L7TEqMGOEGxW8AyJKxkcQkVJnQwtjHi3g+1kqvGp2jN5RX4cAUfeOKD1U6xZfvY15lsy79D30GZoQY1y5JwOmdtqqUzYNt"
        b"zqIOMQpPhum0bTs3TW5LCiDoRcyjW21NRGUebLVtdQPz6G7bOpjjEbxajjk4VboTt/RMeuCYAaKqGHkZm8GnhJbEHh2JfO2G8vMI1RQpL7QQCMck"
        b"cqZjLcLlFyXXUCu93ughR7aJXsrG7mshdFpFMZ4mRTroRm95cwUR7nG5cj8hvaSWr1FVzT5txZ6WCioRns1OtHl6b2tr8M1wcOdzte7cwb+s1rnr"
        b"AGwQSUlubuJBmwbchDfl1je3WqzS2ywRZbTqFsaTb+tuq0ur2oOFv3mPmPbNRmABtCnbelcUh9cT4Zvs1Q8vpFSiHJAWZokIUvxykjM2XWM65js5"
        b"7LaLJvDLxgtptZWuJHdwPE00rd236Oh+51t8Qs1NOfXooW/E5Pymoqbwq3aF9Z4tP4Qee5fX6XJFutyNUM2odIJC5Hypzmy+1xpk57V9n5w1zwMv"
        b"kXJFsrbM3by3k5cHUYnUr58LcL6jLjkv3uoe9bXtkH8fqGnrPQFG66LjHMqRCSaAo4uAULu8+0aYE8MjB8rAOdd3rGddFpvExGqpaVIrG4Q+OTWK"
        b"zFrG2Ik8w2HVRGBRzvjEb2pOfEI9dGN+3dyR/lpOLX4eOM70Imt71JpFDJ4dadSC1qBWdbk/TsJk3pJdVjP+XrIXXmUKMTLW5UsseD+MSlbdeN2X"
        b"X7IrhhbZfWHn3Gtsiyh2rR32in35Z69YB1/XEyLaXL4La3SplMKiHcHa4RLOxRKglhomp2XQx6sLErsUSKWNo3e3hN5dwK32sEr1TNJ8m2Doyiz9"
        b"NkU/x6xN4wncSlDIg2tFghZo0G+bcylr3a8jl6J5RUrMFzKTih3EFNEITlVeYUgAUU1eTFFzN97PGq3Q5CHgucPf2lZFw8tcwC2MKRkJGm7Vm76Y"
        b"MAvgmASS5hUjzY7Jrykttg4C6wpvZanJ9oE3DXbuqc0JISUb695wZqvybHUDDVzLAevZYhIXZXu+fuADi3C4WrJOzPpat1JJvcmT7VUs402QsmVO"
        b"3ZSnUvSQwKQpdQGJz0VlQElWj8StUvyTUAVZ8aPdPz1/Srdqhtx2UnCUVfZnRjDRfIlhEkpDiLkEkUrYiEYH2fHULZgb1yuPflL1hBSrkeI0jBZm"
        b"mbc3vQKtGpw5x1WU6o065bAETYMjeyFVpl1lPkniWNLjP9t9+MTWeMEG+8VdHkkFNw13lZJlVgfhVTmjbpO63EuLqTGIzS5JlTpjYOJ0MU6J/sAq"
        b"3PECU2p5RGd2ET06NIYxYwOmxRK+s1vMo0YJVd8J2I1iuLEfAILevWt8/4iuYnR90I7eNV6aX9FXX0Xb/Og7/9EtfrTvP7p9cGCwW2Z6f0eHgC3O"
        b"ziva0Kd9M0HMpmL7pXVJfsoie4q4TzVe34d/EUxSm5xH54IEPfQSsgLQ6yNFlxQytPqhvgkNhppR5CPJHbPkrF/GyUmFq4bkQ2h0o8Nhgko1hzYa"
        b"1Urv3BNdKLnWJhQ8tsyIiDTWIY19zKD1LQgrFzWKP/blfSqzfpnkOQoqIY4qzqFzYAZ0hzkmj1uTuZV4MaMOBGbvoPWD6FDE62x2cajGOqcUlhFC"
        b"xbAmZnBqWFEKmqQamip8kUBFSP9cGBmnUohQVYaHvoq3yLIOUxSve+Ibqe8L05+oH2V1F20no1MzD5NcCTQChdiqJ7XCLM9JrIFcNhEmpeo8smCV"
        b"XzQNV5OMpgFGnVNgz5TmSQ7LKydzlM7ixdklU5FyV5B1xKGLc+Zwh/KpJnBnKeeKsWZZJx+7obIZv0PK2UO/pDPDi5dq2JTV5GVp9LDOQnLkfkq4"
        b"ZPoY5PUIWVc48gQiu5WBzRkFc9PhezK8370b/Ij9PCpqtpILZ1poUSbo811yEa1Qd/ks/B3iqQ8x80tOJJwctTegwgjXtIDTEpy7uPJcmG50lPK4"
        b"cRG5hoWUx9eULUh3wgTHg9TrrpNvxA5LBt6AD2lp8zOAcmXIoJpUsAGag/o6e/AZUxOvk4AOJStnF8xnDh4iO5aEm5xch3Olgbv71eaohXg7Qg1K"
        b"swwcF9xsq2DjZicsmyiYofuVFJDK42gNYDaoXI3gqlatx/JX19S0E/7zWPUae8a9enO4GKUxMcmnpb4VHqZfPYVfd2R/e0Q70+GUQ6VDC7TRIH9I"
        b"T3W0LFyJKi8nkg+Cl0KUZDiR+5ZW681cvazpNOtmqHlfvDk+UaiwWnQ7UbrNProbSrJDuVInnPqm9hb67Llh2E7dHV5y4Zdy4L/FLf6FU6bz9mZL"
        b"AIgn2YLuTlOISFBT80X5W+uSUCXqrv9rzYoutbotLBEJ3U8zoy+4aD5jdmUb+uUXn55XEt5+GM3OS6d16JvixcOO3QmMpAohUGwJJerZ9lLcqkNn"
        b"17L7MD4X8bFGfvo169vqGlxIcZhH2Wk3eiP5iZjSQEGynC05xRTreMXxIz7KswnxFoTmp4mZgNwIZyzcmirwpsaC6bxqTvl0jFSVFT1KThcYWPON"
        b"b6nF+6N3/3L/4Kv7G6lUFuHGD7rvNg+gQMEvP59psVCRybh922ol6lT5NjnePZ03DyXK9+L9+/yrHfyn2Wi++5fGwVetxi836K8b9NeN1mE7aqSN"
        b"lgzMswq9QKd0ls3pu22eyvTdrYOWVyfgws1rfkqjq4x335MCncuxqeu28Xt1Yy4VBTGdWo2OVch0WTfwdJLF5qNgijUS9B/+QJ+L6+Ksfr7w9p6f"
        b"NrGdzQaDTKOFYiz+Y4EhDbHAYk5YA8ULoRHG9lfLRapqvQUvc+qJV+PFezxu+dNBrV+CBoUjPrEVB2aAxJ0VO1xnp/WaNbzR08NfdH5apcb5nubt"
        b"g5sbLQ4Gl61cpX7DKd7mCij8lIXpZmn3W/Y9RsUR2N+3+LeZZnTZnlkNXO3Wme5aJr932W28VDRH1F650DjncsxYm5t8lBwrNY41wmBqLH9I/hWf"
        b"uZRgtGcFUk5y8jhYgtknDyYjsTlwkJOGSMFofDZPpOZ93tXojUlcpLOthwUfjuSZAPfXJlpiIzlYT14f0SQlBdiMl6n1jr3vLwkkOggCBWlnTCDJ"
        b"8tb2UcLzaEcyeLN59C47gJc/VEy/RPgpcTT0aOuu92ibH93DE3mA81Dzn/aOwJigd+671Om9ljebUvtm/QflSQTzumVmb2fjRZnPhBp70WOMPH40"
        b"l6y8JnrTnJs5tK3tNo/MWYOfP3vytlH5rAzhvN/2+7sedAdvtjdb5fj443R0jZlvbV49BY5W0oGCGfgv7rXCwjqicWbN8DRefIT/Kv3Y/Pu//Xf6"
        b"Z+tOmyTtmVpQkcB5tJDiqZiq0ZmpB4QMtyE+JFKdALezLoFTiy9M0QEt3112xpZAIZPM9OjMOoFLJ17dKnhel7fN4NF23yWFQqjY7VKYoK/KNHjE"
        b"Z715OhpBoclRhFt9p9/XlFCmdBhv007kgvm2vEgc81r749rA/qPNLc7SrM/u49GQSak++ZaffN2yE9muTqQyzvBeZZzhN9VH8cormXbGUi1ekk8E"
        b"7MNb1XXyAgaVBQxG3hPZ28Ht6qN71UcDd41gGAz7Dd0u4QFWVuGhgwF7bzF36hZz96BtUMdr+nVd03sH/n0U6bnQC5pP//IbSspo/5QcvYlwDw0I"
        b"BVGLAGkNWa9zdCZ/9KIf39wjUpTl+VlLLZaAfnVbMJfUx+RMUNBoE+irF/IZUqu26EZE4hOpsZRHW7fZ10V9W2xdTfS2ebr9lLb+OB3wQrmnP3Ec"
        b"AQSSYYDeMBp9inOlBVyXLo9e7BI9RfceWiIC4jp0eBOwWSa7qHCoRPft86dPG3Vt7oE6a6Ofdh+9qVJmUIF5lrOVxyMEeEQHCeisowWCBSO4SCEg"
        b"rjwsfc3/ATVp1Vgg+YLzGlfawegLBlRm4bDIjIj1AAAaIfRz96D+2Avu4yZ+fA461N0O2tNdhOdtnt4ajUYrbgtteM81LCFCdQkv6pdwx1vBndIC"
        b"uOwuIxsaGFq8PapdmImoYx442HezP61VeyDBi2YlyDm25dbd1NBG4iy2brfCVlcu+k+/2rk5GcbtCKBJmCX/0R2fZ/Jf3DWsU9jnuNzn19U+763q"
        b"85tyn+W9PQl3c1zdNkFK7Y836KZu1B/0zC4ho2V9a+w8X62CFYyCmE+axFaz6oBlc2NFEJIp3hQge1oUQB08TxYZ2BAbwCa6RglW6/J8CDdEJWz9"
        b"08UbjQ3jYoXIrb7Tz2nvlLtVNQJ7gDHJPI9M0jsx/xUSDiA/5O9Gw5gBTUK+muAvr3Jg4V5I8UELcoH2wnOGkCkYfHQU+14NsDr+afNAOYx732D0"
        b"Cj/NhJ3n8ebVd14mlIBpd53WXwz8/XfPn95zHYS888pZjZgZkYdbB5Zlst2UmMlABVG60RhM6cxxnIGXvFVEeECboyqJ1qFTfwznFW5dF7MpZ8Ej"
        b"GR5ODMz50gda4YfT3JsK6Ms59+gM2sMURS4ZjpqurCKqqziHQv6kZSsLiNe5QyOtVyCzsi6OHBAVFErWTMfRfJwVWY/Z9L8sk+Sv4N1tCV+3qm/o"
        b"yd3bm67CQHZqLB28KSnsN9Fm99a28XXkqgSaCoag1hnputFe5nlOatUcHYf6RZyXyBwc08eVwTlekKNJ2IHdxIME2zfN2IOa9tVUU7JRJ5yGnrbm"
        b"WFKmwdVbsZ0L3qi/ptmauizfmCODDbwhURlpmsM7+RTltR+9/hOc6+nXM/31TKJEnllP+1ChKMW8xFOTswoh0krriNJQUvwGQ5jKnfy30ZNiVO3f"
        b"VBi97keYoq9hCMrE2opIpjqSqHBcl9FXCnylwrCXfagHFnxZn+HNriEofXrZJnuuOfKRUWLpoFBhWZqw6S3bOiVy3xumCi737Qq0bwXOzpfiGYeq"
        b"ciWf7spKZAb7HSxZP0YOYirGuSkpqUXSR0AqW1nJuN6K7twJ6GDdJUL21Nadk1JqFpG42pegVzqT+pinKZeqx5QZ91FQiOOrpTRJpQ4ZiTWvX+0q"
        b"7LriAEqwxFVf6RWLNlWSZdBU60gppv7t3x2qOorI9ApGsGTYU4fuiTGkmap7xrFHKsTBPDCqTSdialAFmCsVtWw9rYqn9CUFz0rRVCtIg4KrEgPT"
        b"+wODDw8eGMJg+KSQNpRqYHnKcI3owSgA9bJG3WFri4iJh7s9wQBlHU0c0KXdmELBD3xSYjr6DAryJcRjNd0I3HDhKZv0uFIjxD0pQ4VIjokLBWNP"
        b"ZFe0MStwOePy51hBQC0jGmuMp4RJYaCHZjQjLjAhSZSdiQmmsrm6HmMufNsZf2BTOEj8gl2hIAkNklSjVUdeLIOdtdWHtK1z8e8NDAFv3m63q60O"
        b"unCHbmpF5Z37Udxlz9ROdMR/+GkkMGU/M47sw04UJPPIl1NiTbkr+pP4+aQrFrVNm81DdlO/U29wT1e3GejqvvWbAc4kDSFRZt1qOniJLEUVQZ6R"
        b"/4pNziU/ZCz9TMd/l968aSLIaX3iqcsNOI2eMn7Sb2dHPuUFGUkec+nsSAlBP3sKdVZKegqxQVJqewZCx7SHSX3+uPf6lVjCfH5cO79WNXB52NPM"
        b"ULUM6nml2ulIqlAPrU9YzMQSPhpwqTWRNCC3fkDbDcQKZ3Otqcl1tGZaEbYXPUsWw4UaWzjmXhxzuL2xrB7yzyYMlOJrKI9BSSQdsOik48Wxcp6W"
        b"LxvH80TDX3JcMVM+keZowlGUvI+23rvUZJ4RntNCpEYYj7sxj2fED0ePQDegZcbNXIw7SgxMUUP+WcU82Yg3vAC6KeCkOWcCeztg2XiintW0ubIc"
        b"vCkFr8CihUJ6n3vsHuqKi4/JEibPiFVnSHun3ro9mSKW0EKUxaeEpNvN6OLAfZInrBKG2XkvKZotD1G5Nw9Lf9fkMbsMUPRbfmWzEirq2DoeB5NK"
        b"T/k4HekIyp/JwlypUPn9O3/19BJT7I7j3Owa9IXc9X05lrKHPrePh8PA1Ow7T3MWVLrPpuw5LUdiiKc1avt6Hk7Czyw5IIJFb3zunRv/DI4NGyY7"
        b"xB+5DiPdjuVMNsSeFfqwpyQrZO1KS9MwxgbMBc9kIMNScgFwLvl4vEzy3I4Vbo1R0siy3Lo4jTU21j7h5FZ16zMArXugxmi3XOzugb9a9xRp6Nwn"
        b"/WvN8ap9buluajjGlVupXYsdyuX2ump9XSkGhcCGZuMcUTB1w/oojo9bl8yhZPI+1zA3D8WIGxStEJcMVmQzTx3bY+msAQWNWSUCbozciJxG+j4R"
        b"KtSlSEQViVhGOXqo06S+vUnSpxBGXA6Itkm70CKJAN4dcB3iQipGDHEWd89UgGGFjsLtBhEl3iVpNURo8KBLYESrM+367oKzXLV75V1wLme8Scvb"
        b"Fk+BYTKClo92/qxndsB5IUk+dVYiqtQPpxZiBz6li2yGK6mlwYh0U2rgPEfMmCzAiANnHjD3TZaD5QJBm290Ks16ngCaXwU9nUeYWI6ovsl777m/"
        b"OHWVhxIn3TBPvLtxvDeeC015U/mFbKiXJjceSjJBSTM0lViGIJAMr/XmkKamEUaRLI6axgb/eMIBv6sy7eq/Z+p9ZsgHguC4nLqlOfWhb0QWQDg6"
        b"SylMG7HUXWMeFN08SRdvGbA1FYfLuWUKwg4mcZ5Hb8Tl7TuO3RdrWB79CChmEY/gvfmBwbIdDaxnzuXYxumuLMYJn2PZGzTnZACcjkQ7M/CsricO"
        b"RR0OsqSsiJiJbI3iFZOzbnDl2uT3uG597sXhnyzHJLqFB77cTK9nHGFSfrwnjIFuon2nMSwCNPykgAupkZC9ljnnKiCAFB/dfuT9D0FdeBrRVS5x"
        b"V/SXEKRfBD5cPxLbYseMSv1w+h6GRZdFhp0lNZAfoUR+Z5P6nlxnYSReG+SlM0YdT/o2RnEH1xvLySu6o97Oo0BpRWdj5T41UtieFFNW9SQB5L9w"
        b"QqtfOPcU/cN5bMJ8fK5DL+C7v2Kh3CRl1yeOnwpSi7WgV6euFWu8NcuDl3X9+x0bpYwnY6DeNZI+GI9wQo/l/HhBO+G6N87bdVPX7k0T6+ReTdfW"
        b"9rOhu84H8eyNl6anDJInY4k08BzWjbM6B6xgKR6WUE9vV4BTCZQw5nXgCQ2frICpWnjyc7HoAB4IaFBsHQyY7Eqya148ctvgjbgwm1wOrlfgK/LK"
        b"rJhjbBHaoiOzV0Iem0XoX95y/Xp2sFUAazTxYjrQyFbJd7Jh0zO5HjWp12WEY5FwuTNx8OtwxiE/0QrNXEISPKomngA+/VOVSYn8YRuSoYTJC/DB"
        b"/2NfGwcPn2ScnGfTJ57JX9wTXJPfcK0Trc/N2kdTnrSIHv68xI9S/qFBBhWVy3NjuiKREBANTr+5SKaoKYnfMaoTC4znLSeMSw4crdkp4f2cNLbr"
        b"5lrSmtZigujJ0dJXxB3FC0n5ZVNyuV491av5E6XBmrI9vIYf9XmzZUQkC17mE3CCZonB1TSppwKuGyn7yzRgMrRlyxVnggtF4b2mO8YH3UFpKEn6"
        b"F4nUOE853cxoAmz2qNQkyxly6qYHU/RE6mXlRab5DswhZVyIeujcFzjzHHeKc3UlcuCVLjc9ylHR3ryeNVvM6TiIc/2CLiwkyZYJHpukI5vQhKh8"
        b"X4t5Eytj4sHh7mf6Ws7gtQRNPqeX44SdusFtpRii2xcWgEaaqXLH0+2vecs3GfC5HPwyRmpFpPASL17MGfUFRe8k2bGYVzpl9edC/Z6fvn7x4vVP"
        b"H/afP/4eK4f+Rjgc20GT9kM18Wt2TzyU8YHsCnFDAJYODeJGLL2JtiP1IyQ5/lKj8FqlKHzxcubLF+spo4CyqIFcpaP++Hz3pzev3+5/+H73z63+"
        b"agmgvFCljUpHhZ87xvHa5HPYgX5g8E4mibK70hMKckjVYRPFRIRF4mBNkY7osZ4o0vxWoLqntAtoidOj64oOa5j60+CkGkda3BmkivgAMZAhsDJZ"
        b"YCHYszg/mw0Ufz44tj7EOuRz7ZdvkQdA9IQzJffrbhdv735iIdEpW7nYdKrO6xDlCQ24Thozg6pjJdm67yUmtEuWzPrMfQALUOh3dsxCZ1O+lGLY"
        b"uF/TYavNIIOt9IFGSpJJf5yt+SebPfJMcDjLvRx5JyaACoVlkDErs/n0bMSunR8xM0IYEN9uE0oAlF1yzZNs8ZGe4gACeuN5tgTSiB+iUXnh5b03"
        b"1Qy8Jr4vnhQEcPIPMtoR3Tu/8BudxLOCT/0dUv3zbrc56z/t9oPwN6QcfXRQSfSN2Atx4A/8AdU4I5XQm2E++BPINDK+UbI+EMMIrW/YzEGQ9HVO"
        b"V3nzhO0v3VRSqZ5AW2eKbdHDVhcSLOunTlqtWqVBE0M+qIyRdwVAWq0HXS93XxmsJdgLtYMBX/xL3yBzhkvlzDAEjyeX+k9iYTlAI5cMH1zJW6sD"
        b"nszUQ1wh6iROoZzqEOcJH1exziFzH/tv/WWJS2aR4D6DvyqDGlQCXBoF17pxclnjjHLu0vMFeV+U5dTsJVHW6dnqBFq98Rv9WgG1ImdWRMUvIC41"
        b"TPJqmalW1lktuNSKHqvEiFoZwFzNDyPha/hwJFWpY0/FcYdhgUgKJ2QXQz0ODUS773Opjo0dZykXF4levd6HY05SeHkTvNsY9rjlArVEL+FNV/KA"
        b"K5i5ioTuJ2zvV8RtK0LbT1oaBFja1FCKtl30ry1o/INChmZNYrzaiW7eNEJH33BKjJhNvTBPXUigr8rkyiKMrnYyTe7S4ySdwrHJWhrfMsCUn6cA"
        b"ym6mYAi7sw8ItsbppGlSutj6Wtwn0S1RPWKjZRTfunDaJSKRjs6cyUEMDBeOt+POTZoWiXgNSIXTZaH3Rr9GO3V16peeR3Y0cR5ntXSUxyaDMUYC"
        b"nfg5sT4FOmio2rLRZr1Wz5+DtTXoJP31WfrtcfVGwnvLwgjxEZoOPWruf0P7u7XVCqj865knDww+Sok5otHxnDlDF1Br3Xs4m0exiGe5MMlOKID6"
        b"D0VYiWBohmnBPFMHDZdubHJjcO8if3Kyn3E6F+UwPAqFL+QABiEvbAcrmPsX56EzES9KsoVlEFVqgTq5y5F6PvNf5lCUR4TBMiQX5onCyY53SYTg"
        b"bLticsKWTs7xzvnHLHiE31RIk+NQPw+NUT36Wpgsu2BxGd9V0Pk82vjKWR4LuZUl05kmUKJzMrueG08zlaqRa4Y4TBIDoq82rL3PFoYOMX8FVa5B"
        b"41BsFQxhh9AiLiQl9lBD01BMhqh1bpL8YARJu4tyKtIVO4EL+LGuX4nyhncr2ips3trgWCFSDxh8J3aUNrUU7qvMiAUBTRHlEQdZNXvUzEZZeE97"
        b"B6kvvdPEClDq2eeEykYqY5S0h+uPQY8DhYaHl6l/ibvNFSfiwSLOx2vXpfQa9jzhMk2yWez7ZBbGY/S8y7utL8ywPaNXeaIPkHaSDqznzk5zmPZ8"
        b"zuaizYtVB7QLP3aahlfoc9eWt7Hyyr/yZItU1QM92aLM5ICGJZNREF7hh08EvAlPgH+UJiX3Qqt8txkkeJt0BOQLJOtbQNVM82m6hBFt1Wu2JLNS"
        b"R2Xzpmq+W44OKyokydx4WirsiJbf5uzm84JsLvSchd7KDWNUAnzNsI/dhNUBUNFErzTjGHN1OfuiGeH+huglWatstaAqIAvSic8sUJG9Sb3c6/jI"
        b"aRxhrYS7ARYwsbVYXHfEvsVIOD1J/xoPMyFiTLw0TVeC7rRs2NDhdgUS/iHc/q2Qeu1z2K4AEPnGqVeT8u3MFKHn6D5vWZ6BENAxCkVdwYtVUeA6"
        b"8/NZZGyO+O+FAgs/5x8Oe2zb6H7k5XxzV2Jl1WsVHtTmnGsHOSFt19BGX7nQkBsoOf2voDbAUch0Ds7aTKnfABpdIaLV44UFagj1hQr0qtaVtqUa"
        b"VsmmwrxVw3LcKFsPbf42sH0Dya5iQs65DyRu61oQN/lQQhBX0daI//Fwnx7AC1Qh/JyZZd8B5j8CvMGh8MzEWd5TW/9WkM1tTECXOp3XzdYf0HTg"
        b"D4MU8Lail+Ti/iwo12SGbZlD/3oL9JUU7phrwFxLBJWm9BnqkLKNzzPbdYnINx0PSWT+eMmVurQsm32jXlsM7/YhQA+GQMEn9xwZjj9IPtC8/E4K"
        b"MvRKtRdQSqJpHNujwPHLU7ILluEuMhTUWZ7MVcuijRFoIuIqJimKqVo/CQ7VgOSxSAZwEskjUb5mWbdGhmWW/DLlVagaWasBb5/bLsuPYMOY/eD5"
        b"Ki9kb2Z7Z/AVYSpriJUIOqw4NzpnzZFHeAa1c7xIMU8T/FUop+4x6V32MGIGsE52+wyBy37zBQLef7ywVuI96oW1Gp3LTkCCrqYxF7bPX0NOgzoB"
        b"aZC0RH35lrHXS1CUT1LTZojtiBlgpS+2pqgVQiwe1iPQs1io+7l6ImjIRYTvTHn3gfwLbqoUzsMJm/Q1bA3Hi3gqZVLwgFi4T2JW5VuKdqjn2Sn8"
        b"VXN8F1fp9j0uAtUJa00GMMnM1NqKql0IgbHcpuX9pCwDeD/j6GfmjXt2Ub1kFyET6a0dfZq/a7rlPam/b6X8sPMYlNS0tAoU9HNLGqY2A22jVb4U"
        b"F92BuRpu325VuzS5jLXHSg5jP+G89sXZBWq68tLCEpPTlVTOxouZ0PzQUSjJX5ucpjARrZ9LxxeHgRnHpOninlDvIEzO9T6/udG6Kpf9ZpjLflqX"
        b"zH4rSGZ//Rz2U01iv/K0gv1o2FwkQX5ApnrD8Nis37InV0cXZRTXKhYLVfLFw7Yagphx/OOeFzQYpt7yZat4KBy2wKVfSaIe+NX+txLWWVUbAvsl"
        b"nXqg/x8MqlbZvQpM/TTLq8DUuE670tgGVFuh1RoZ/iUvAEeySlZcqdjLDLjUWZmnCWqNcGQrjjw8J+7FbCnDxerzMZjz7qASoRGWCxE/t7CSiwfR"
        b"ksuOHfGDW/HaUFMH1n71ax7AbZas9teQ9y8pB+mpw9S1uyre961QZ68VwUKWvHpekmf4eklObQnHVb3MHa7CMIjn8nLNF+s5ule8NeMIAK3QwbH5"
        b"nNZ1iIjIKayAXESbAxnjSfoRPiKuq9LN1pcLXTIz8zVqAr26v4YKxJ5peFWVTU/XExE55YbYl1wFU3u5tXxhSbKxG1mpHGNS6cTQiKAPRziqvXjN"
        b"AnpdNX8F39bJiJ8pjga3llVxtKM6JYsv2BBUIUcS0XUsu2dK5jotg8mkwhmFfXlfI9m1r63opZRIEa1E7BI3L9gb2iYkFmBm0MTgJmjeeus53+Rq"
        b"hVgJp4ekQbgg9aW1QpxVSRqYrxEqdnbCSr1BdqCSmukaeqQ6FVJJwL/w4pdC2UZKc8NzRkf3MjOHsrY3B84Bff1JVOR9NTd7KjiFlxqlnKePC2RK"
        b"60Iw00yBK+v5cpFRPo52WAh4Fk9VR23jK0zo6zxLZxKIXfj1fmtL2a48YtnbqhYlkKqvxjy30hJGaMn7nvEUGySrxSKndbMKAKt8K0XxLoRIs0Z+"
        b"yVmOXgqlaXvZV9SYKvp51vxEqPvAml2ZRRw4dNPA6QJ4el2ECBV/ZXH2i5V/l4u413YrCJlgm51GMvsLF3YZMoQhi9e7Wep1fPVXwWW04DJ133X1"
        b"eZUuq3q8NasW3Q9CMIJoicBjUMO3pGxTEKXh+rLhGgxijM1jBmKxIcez/AQhT5LBy/eA1TrvD11Xxu9shfzP/kZedWLGFI/Uc+EC1xsSh4jPuvNj"
        b"tNQEQlKc5+gRXsfOWX6BOqK0+qN06PXFrKeUvzKjO6fkehcu72SdLqKKNleLOtqv+ekLM7Wje9LN5pqvD38QWbnBrwYnfoRcOW7nvlSBExmlZUrH"
        b"OZFFFTbuf70VgVguRoxkmuj2HVB8FD80VSVsJ85cXesHd8GdSDkblr16YWlyrjKB7M/5F2Fxyc1OfUGb/lRqObESLvkQbeKh2MPXINaKmuYWmJBB"
        b"yPao+rJ0IjDLOlU0Z4u8emOodim2gVrTPJl8SvKuv3x/ccYR1+rvyz5srcALToxY/XJvK41cV5q5PIitJ7v/4FWMJIL29jVVn8wVdNkl3DYhXnHe"
        b"SfOy1MN+qbabple00ZrMmMaiXC1XxWWIlA3IWytvVmT/+7/zYrXMunD1wS5zfpf/xLesJswRF1k/naMIJgw6kpjRbSHr6vBJaeRSzaHPmQAnaAjr"
        b"/kp53p6qabwivd5M9J5gr99DpCDaUG5a2MSN9XPq+KJL8z8MPzFB1fhu/Zwu1mfwRW9dbFQ7OexfZapIZjmJbo+1y6bpuyK3u88CFGqGM1g/p/Vc"
        b"HLb1BALJNxiW8yhdNlrFp42rUxFaahnKADFdNIbnuvYZN4YcAv23v5LZ8p4rwOGf/j9K5nZLeditPMye2rYKXc/U6eQym5DCuIBnIkWufGFalD68"
        b"WX72Va0MKg4AvgpI2osyWNSWbb87V+7ZM/u4mlqlUqM2QZzyaaDSM6t5Yl2VCu1IfwFkN/WIRJXJus2hrbMsek1lIMWQuxZyqTyYph9w01WVKbG7"
        b"fkT+F6HpNZF0/RywQgwVeHotyfPl6KpVaY7yyieKX843qRrD4CG6SSEXD0vMqFXE0hic5NXmWXTFWmUjWm1TwLyMoDoyenexMpWcuj1uIFl0L8IQ"
        b"GMFQ/3skrFHSbGlGDXXXjksLEj03L0jUYaV5mzmULKA+mWFtE/MOjD9c85bRrKdKLMR6nTgac13fkdKiFCygPMfSSlr0kJX1YwfkCy+V22rFfam+"
        b"yaYUNwk7kDonn89KrLAHmPm9Sw9KbIcf65BeGgQgMC0lKlbKVyZXcy1ACyZfYlnoVySVahDE9fciukqZ/A9wNxZ6vO5LHYY67qu78z4NimK2QWa4"
        b"nMaFVN8LIOWCqBvnjrE6bVuJLHhuC5IF0uwlvGPkTc4zGfm5oKux+5ZUaQUxKW8fpne/RqSJTWev0FRvXbqMApUJym/AWUoUXQDqTKB+wvM3onX3"
        b"mChOosaMl6mHUIb663PpPHS4En5kI1vkl6lN9+Baq/ocBvAz2DcLGy5j5MVaDXP3WezbJe5VQXKk5DTNkdRXDHPOy1LOrsiWzN6kRV91aexLEhs/"
        b"GS+bUjsqS6Oxq7a9XIxiNfJKQoWFjpA7a+/VrLzngBVkZirZl0pJm7zoa48U1yu3ph+HqVVt1cwgkAkqPL63LHh0Yx94Q3UX9OL1j8KwisDYtujH"
        b"WS8ViPmsWIQFXeNLttqbm5v4P+lnMI4X8aCAwTN6aCJWMROOBve8+2xlYFS4LFzONSLqH53PHHiHnlZ8sZEZCg26RsmCzEk70J9RVXLyHAgyUGWY"
        b"4PBBIvnSPQBDFI1oT9k3RG0ADhB4sDcYxzsC7BT99+5tPg2rwazjEzieoZZL0CqCXCiRV/KK/mxK16lF3RVyopkL2FiuonjI8+myaMJBFMQ7dPXu"
        b"Dn4SfTe/+U4vgVEJJtQcicgHRlSeSC8AlXp9kAZnvH61K515mYCNDzWB0M9ZOsvbNnhaPCo5+XCYj1ihdk3jT9in0+Tq4BNssnyEI9TwRs6uwSof"
        b"ODUvOW9Z11TbE6BREFPI8QkGUqRCmLTYEjqoXXZvyPnVXhx68l+gMNDrlXYc+XyxV+rr4l/vQYARFsl8MIAiuMlX0J1rwXm9h5x/o2Iz63vxEKHm"
        b"hlqpU/mMedXp9KwblwBNL6wnbkq7WAnmy5wLAcVVOu1BQv3a6+n3r7ipqxavFctNOG5PTII+hvrejNWyQaFf1/+RGa9yGcNRrHQZC1dSKXniZVBZ"
        b"OX0Vg+pdviRresnlqyw3ogO9CYTQMZ9eof+t63IJsH9/Sqrgx51fi1uo3qI+LaxhFLws9O0aBRiDkBgaTIJ48YLmK5vJKQGB3skSztZWswQtJdb7"
        b"AZtn3eqRm5zI9yNvXjouDHb24FYywn72oLXrmRYx9esyX3VoEfLWIYC4zPes6nshu+Q8F2G4MEnie9Gbtz+82v0AT5e9dmQSxJvHrF8qS04CWGF9"
        b"rv5vDUXUmzoTXQI+LkzfmP9MbOb+rTAg/yFruzixllfxvpoLUdW7QYiXcvYcWmn4UrYJ2rQbXOInjt68+s6Zt43rlWSWkxRDpah/0xnJociaaIL/"
        b"wdhKDkv2+WKHQU5x6nvg8Ka2XQZJF9/vp7VjSWgo8wM7Q3Io5xHwUi0aRb2qhAObv/RoI9YkcwH9R9NUeqVEJKHN5ExUtRusqYWDg9k87HJXAxA0"
        b"Bu/Q1m6RyDGtuGI9CYxVFlGogs8y0SAMJswXB8YK+mtJrGJgQaQ+ca1QM67UhcdPs1VW4Jghc6/UN+JSrRqlMYNbkCZ19t14Lw0zNLEdrIQ7v/hH"
        b"HF8v920t5Ur2UwKaUkbjygtJjNn/bEW8HxDergkapw3uqdnalW3pQZF1cnG6fj7G1dn6NfTwVyr/5zNjoZNwVjkUY6D3wpNEvWDfUMeeZOXrTepd"
        b"L8ogzPGP/VKEb11QtO+gWO8pZ9MnldUqmlKIA2kO3zIcmqBzxmtriPfo3fp5Nrv4+7/9D1YHVr+hN7UWsrIv3rXph/oM9cr2L2f9D6xlvvnK2apy"
        b"IoxSpOkk1kTOn2dKWWEI3WxHvk1lhTElsGRf36QCBJixebvGslK2pHyWq4BLSOUUZ14+KlaeVULNVqrZwpb1UY+VJLar4h6vUCrX2HXE1NgL4FRu"
        b"4M806Pje1LDSZicq60MhJGoR0dvly9EoPQWgZlKMku6vAV24c+Rk8QreBZ6ihpVUUUA8oAnQ+Fa34j07jfK8feNmMZ2/Eq3M4fy4I4SJ/pE6TTRY"
        b"hgCoItMUTbfutlTrso265D4Js929XhZCKbn81f7LNx+ePH8LwNahSkZOcOGoY92ySTtXcmp+h+3onfZ3oGwau8N1+fSa0tu5oeOfLeQK1agfV5bY"
        b"1ivnhK4u+fuHxURiPuoC7L4sasEzBgCHOpBQr5Eu60tjBc51N/hM6kPRSxFTlS++0GhV7vrO5V3Pso6i45f0/vX25b3L4XfAP5B88kUj3Lp8BD5M"
        b"oP7ndl6rhTAjVIFGVyJJ+y8LPWNO9Irgs2u5pbCw8+q7Gxp5eBxDI29jj0pBR5Z1t8JIPDcd0ZUoZQptIVEOR0IOMC8p5BcGGRkU5vRGVRGvjKy1"
        b"2/zZGFw6jCr6NkK5bGXMZvQb4refU6Uu3OQqiBPIXhGIsjKrSs0aSvZ8/2BX2PHFj8McrRfe9Nuf8q8TGFa12dfTf4lpsOJ4TTB2NdKsZLX/7WPN"
        b"anbz+iFql1rOHe+60lFmNdYFOCYppcH9MKcUoJzh/K+NdF9ueOflrDK9X9dV6Dcwu1/f6H7tLE/Xlg6uJxn8GlLBCnO96O5esqUu1NR5GhpXA+Yo"
        b"XnSj3VnhJFZxO5RiWkghqGmVTSZ2a93TUhVBYnYOUxGBgFPhc/p5UStLfH06M5e2ygRrLmAAlt+eZoNiceFHiLt/+5/D9DiTLPJeXk/OseMm7qqs"
        b"IH+a1TWGZXSqKTxErehSnms5C6sG07lKSUeTtUM1UpwJui4HtGothxCdSQziPPkJRyg006EfqM0EoJqtF4quOecKCuIfLloutiodMhOkabhtYEMN"
        b"4Go0RDr09DXDIP0ROyH6eYyMtoa9gX+341cd/nVTHplBVuY98lRBiwTVp3IGt7xPGzpJpEoYDpCVH+IfjTzvv1W6JH/zStEjLn+8EIpWTV4aoyjU"
        b"JiFtCCjKF6kPrq8qMN0i088bngzgu+mFuNTcEvXUxiTb9lRW7Tp0MaoqT+nLRRyWc62MrHnXOVw6X87pwJIhl8Thvqr4pTryrp9rVbXV9Sp7zQlp"
        b"cz0iMZXl43UYSYtp84maYFbG4Opm1eZmDvWK5YPyE7x/jnrR++5aesaKlvE3S/tU0dPXpn76P5Z2G7O5OvM2A3I52bt/Rfb8HO/GpYVzDjP5F4B3"
        b"6UBtcSOTAICP1ubtA4CJDlbSRcuFyVlBVdEt1h3pDc9FHrDDeBk1Ahg3sXUjLm0CPNHLx1ZoCWp3VZOGzCQAZDCJp/P6bzzGyQy7+5clcSXNGTtR"
        b"BKaQVs2F5FezD3MwYqJ71WIx7KqLpmJxgamDf8l8IOVX3eqgfTTxMh2jSQ+VnjXBgPbm0yu3dSmddJDD+f1XQA3OWdgbP8mQd9Z6Qv9MfTSlNFXI"
        b"IEjxAIMj+FWzqVphAP9cgzl0lMMyiDCnNOn4JvFRMoEDxcShq7pgjD+MJslps9XFPx8QDEt/H8fz5h1iTIpkmn8YgHNbNFuKZl3GvuYw/YRUVJCG"
        b"vm51F1IKu3mrS58dHTdlpNpP/HHAJnzgPra29Bd/2Sy602WRDFv6Jc+/1apmgDKJAeE/fQb/RNbKWDOvvCQmgdP8DWgn/rJMkQt/khYmBEi608tB"
        b"ypXoqXejw5i5kcPIlpQYTNLBR64ThBOmCTziIbxNlk/A7Wln9VZNU/i9sifj5vZ2qzs/bX7jtvVu+Sy6qHtBcFA9nOUizxYfOCmF/5zORKfzICq6"
        b"js+iG7wLafOYh3LNswXB0octGkn/lHPx+kA50lkhHXAT+/HKU/W+hgZOxuQe5LRDcJFDN8+y2Qfe+2bzA2HbTKkc3Way35V6WoAPDwaqAEJnd0NS"
        b"/ud60J8SW3lV6lfObPJIkQskqwaUiSJuid1bovjPsiXceAAV+LgCFpARtBhOCAES010DSF7dsJKg4QHXxRflzGyvSJrp5bk007lytm93n77d3Xv2"
        b"4cXDR7svgll7GTMrswwq6eEcslmxyCZq3OIrQcp5STnKOaftztt1RaeAzF06byLGlStZTgj8v17HRmaUuHU7Ayzc/L3Hh1tZ+UpCefc6hPKaVI/E"
        b"BkPzGvGMyFCjRETp1hP7z0/Pn+w/2+PiUKjeFHJWwQEpX3XSKoOUYwXatb4OAmteCIyBul6dz4SWjrpotX61DZgUq9f/bPf5d8/2ZQPG19qA8eoN"
        b"qHcBufb6FUixAWPegDK0CythQdxULWqKr08B+wY4ihaD/FZvK+I6D3x3taO//9f/xs9vSn8n8eSjEQ8m8ZBFM+tFlSwAhCxxqFKEOzZZAnVgQDum"
        b"9CtDenXnMcgLULOmqZJUOQPmkMzbEnXr+WzQjiu1hD2+augGbWOjdrCtK0bZulb3dCr13fPGFsm8aXttR50tqYB5jX5vXr/XSqc4c9eARTC3s9BU"
        b"3Kf/6tBeYGoZPafp7MNJ89a96/Nn7pwdO1uDBirQ853bc8VN9DHBKN1B7O/D6DSjZyDaeXpMTNtsmImXm1MCQBw4iSXs2njNtctlFiwe1BZdTQtX"
        b"mecxTestqqiEwhMvGLqc81LXzPlMssHHZNh2k8RTaKuwjov+tdDq3qVoBYrnJpg3z2uqlegKaMyeKv20nNBFy54zU0pmLSxw1YkH+Tv+xYXFzClX"
        b"T1KYJ+aSlKy5NHyWVy5Oso4W5HC5cTZs1WOI1MJHNT3WWy90Ev+oP2Th4+7wVLvi6U0SVz1AuhKOrYgmCVcMFCWQr2rODLdjq2XjLdt0ZvalTouV"
        b"h93o+xR+pDZ/FIJaMqnDhlnZIqPK8pWpqWbc5eZ15dtWKoT7l2VngTTLfRnPqvtEB0ruXeKro2NKGqUpDn3qtDKiV6Yz5jbvNg9KUQCffQeENC1k"
        b"gfFLyIPWlXcl7Nqm1DzLSK2KYvZ3/lpbK6Wm/q9wfwHRZDRgSjq0aLJqMeDG/ZXgd0V37+EOIc3quzYlhifwyuxQ8wbEwdvb4UpINNy6vYJyGGnt"
        b"qLlVktwqUtoq5mxE+PwhT6bpEdHJpmXGTHW40m0TZKZidyN305Qhwxtry14zm0jjtUTMcokz3K69cDxuzIc3p3wNtarR//5fRs+KyXFkt5uqB7vu"
        b"6qxJw1+5PAPq2XghzaCnbTvq37qye6mld0XnHJdJUsyM+zb0uK7nUn7E+n7LV12rHn/N8MHmsksISkdo4rtG6X2oFNCpXtp9wxoc/dWVFlelnKbE"
        b"4SqDmqWMfp45opvNekfmIHHcL79EKw7K6hFLG73CshZIDnVHEdwZ1zrSsiazmjxN/civGLki6V4JqiWPb7Zu2Q0t61tNQQvvuVy5jSv3JJBK/gEw"
        b"Lysxykzy77w4gtL3IZVqrUBKZjYDlHRkPhueOTrPl5hXDOQ8vGf5DQxn3O8r6Rfsi8kffKY1adkiwUWQOZjb5ZR1tiXwM4R9C7VPpFqGTOxisKky"
        b"x5yNjA2vWithdR2SikXUmL9atSsJm/TrE8aUM8MQ9W7L20g9fpEeo5R65Wa01S5/2dJsH6XHmsejlGEGqcER2LTjZxg2WLvmclIeOrJOXft+Y16u"
        b"BjNy5XUh8zIZSC4O11xmSv/C6F8CDmaqVx6T0KdLTkKjtkE290HBGcgC/yIFN+dgxKX+YlS5hI/jyIQX1ea4tiH8Qc5kU8DSdMcRHU5XARcDAdcv"
        b"zJVct1p+hy5e8QN30/d9j1DfF6apnikw/4GgtAOhYSSpwFu9srNMrbtMN3ouUStcotNGzCGeyoRQsXuJdfiKj1yOsrgwdqT8Yy4DyzTlqfrs0A53"
        b"ryh8dZWnh6NIMuv6nWyUNwriOdveJCaH1wgILscPi+sIe434g4R835j4vlLJqod8mXd4OTiIXhT6xiVXhiImJzblm6WJJHemc91dDgANLasKi6rA"
        b"GyxNXSjQcHc06UyLxbN2OWGh0KbuNTMEVlyesXrVdV13NBxTtfJceB6lAxF7aDKsO5NPq6UMmUH1dC5h3kM5ZH4GueracsflFqLVbD7myUh9bk68"
        b"VN6atba9FdF8fL4r1LYXq5hgPVmwD2VYreRX91UcvehZshguNE30Ih2MO5ry27rIIfKJDi23AIuIZ5g3kM40h30SIMe16Gd5OuRCGYNFxpbvYzYv"
        b"1kE4TDimw8d7e0brq04JyDDoEk7H9P1oOTG+7J8QouPiNa+Tdv1q2DLb838DfJnTuxzIauWNKvh8CjQQ/rK7cyyqOjxSt8Ac0cUml/fRzs1KXNS6"
        b"1RWIAMQ04QTXUrOue1CBW73RfbKFQstFbqwQ7GovPpyiGmurGo5Tuoh5rVuxBzpEKesJxXGlNJYGKpqhSkaQNhtAeDRIA6qRK5L5Jegg1tkzLS+F"
        b"GUsC7iSJNGWSKHrdRAMd3XkU0Am21PMk2dnbkuy2E37akaeHD51jAlXUZYTXyEQ1QAJ15Ijk9A+yyqZR87Aja9nswudkiwq2uifi2gPVkTr3uGOx"
        b"XCEAKNREXTJVfFU7zyucEozSjWB+s1bvNI1PP5w0b9/drDcuhNogpcyYuVvQKMsw1Geo1fAF69W2763Uq2G4esVasZoAXWXWvErx5t08DMeGcyNZ"
        b"pCJeSFE2SDeXWFshvl7LFFtr0ynp1aReBWTPUMPGMpZ7GSqIvINalB0s1XeR5TB2z+07TpAdzPlKIyZvkovkSvfpHKlIxO9K8pI5Bhsl6RTtjQHC"
        b"L9WiKVEgMiHRQpvd0p0wwh6m6ic6RpG4GeePgNDdbMHhA85i3ZJAz7PZI5gqeVHb56UKuLLiibiUClv8Bk2bWK78JZqjfoUdZPmL2Ed8rIoEfs4T"
        b"tA/b8j4LE9ujl6ab2OuZTVpuNTX+C1dd0g6IOhFhO/O8JqfPajrSEH+xD8R2THwqYryctnzKN06HQ2w+PJc+y0WphI/moXM4ChD11gqLLJi+ujei"
        b"26l7ZSmRwvzF2v8PFlJjNg=="
    ),
    'mods/preview-green/mod.json': (
        b"eNqrVlAqyElMTlWyUlDKy89LVdJRUCrJLMkBCwQUpZZlppYrKdRyAQD37AwM"
    ),
    'mods/preview-green/index.js': (
        b"eNqNjr1uwzAMhHc/xSGTXcQSWnRqkCzdO/UFXIttGMiiQcr5QZF3r2S0ezkQ4PHw3XmPNwmE9unZXTvokgwDAiuNWfSG45ACBWRB32eyjMEgiTBJ"
        b"WCJtYYJ8ZAOlrLfGe0QZghWNUO2GDzIu/Gng5E72Ui11Ug39RRaW+VnpzHTpv5Qo+Wp7LwxOgc8cliHikyMZLHOMtWZpUVNYIZf0X+yDqx83nazh"
        b"aRbN7cb5tdqfvulcoaa27bA/4Pu+BamKrkcDjJJMIrlVbNfd7Yo+q4xk5ujK+bV22ONx19zL7wfYN3QR"
    ),
}
# END GENERATED REFRESH BUNDLE

CANONICAL_MODS = {"agents", "tabs"}
# tabs has no RULES entries: the canonical overlay re-clones it from the shipped base as a
# whole, so patch_base treats the missing list as no rules and --only still accepts it.
# Herdr writes these into each installed mod for its own API; never clone or drop them.
HERDR_GENERATED = {Path("gpui-kit.d.ts"), Path("herdr.d.ts"), Path("jsconfig.json")}
# The checkout ships its own tests beside each clone. The clone never produces them, so a
# rewrite carries them over instead of refusing or silently dropping them.
PRESERVED_SUFFIXES = (".test.mjs",)


def without_generated(entries: dict[Path, int | None]) -> dict[Path, int | None]:
    return {path: mode for path, mode in entries.items() if path not in HERDR_GENERATED}


def embedded_resource(name: str) -> bytes:
    try:
        return zlib.decompress(base64.b64decode(EMBEDDED_RESOURCES[name], validate=True))
    except (KeyError, ValueError, zlib.error) as exc:
        raise Refused(f"embedded refresh resource is missing or damaged: {name}; use a complete script") from exc


def patch_base(original: str, name: str) -> tuple[str, list[str], dict[str, int], set[str]]:
    crlf = original.count("\r\n")
    preferred = "\r\n" if crlf > original.count("\n") - crlf else "\n"
    rules = with_status_clock(name, RULES.get(name, []))
    text, report = apply_rules(original, rules, name, eol=preferred if name in CANONICAL_MODS else None)
    sizes, unknown = {}, set()
    if name in SIZE_MODS:
        text, sizes, unknown = bump_sizes(text)
    return text, report, sizes, unknown


def apply_canonical_overlay(text: str, name: str) -> tuple[str, int]:
    """Replace owned regions, never copy a reference over a live upstream base."""
    from difflib import SequenceMatcher

    reference, _, _, _ = patch_base(embedded_resource(f"{name}.js").decode("utf-8"), name)
    canonical = embedded_resource(f"mods/{name}-green/main.js").decode("utf-8")
    normalize = lambda value: value.replace("\r\n", "\n")
    before, after = (normalize(value).splitlines(keepends=True) for value in (reference, canonical))
    raw = text.splitlines(keepends=True)
    base = [normalize(line) for line in raw]
    edits = []
    cursor = 0
    for group in SequenceMatcher(None, before, after, autojunk=False).get_grouped_opcodes(2):
        first, last = group[0][1], group[-1][2]
        context = before[first:last]
        if not context:
            raise Refused(f"{name}: canonical overlay has no reference context")
        matches = [i for i, line in enumerate(base) if line == context[0] and base[i:i + len(context)] == context]
        if len(matches) != 1 or matches[0] < cursor:
            raise Refused(f"{name}: canonical overlay block {len(edits) + 1} needs one ordered match; "
                          f"found {len(matches)} (installed Herdr mod is incompatible)")
        start = matches[0]
        end = start + len(context)
        replacement = []
        for operation, a, b, c, d in group:
            left, right = start + a - first, start + b - first
            if operation == "equal":
                replacement.extend(raw[left:right])
                continue
            nearby = raw[left:right] or raw[max(start, left - 1):left + 1]
            eol = next(("\r\n" if line.endswith("\r\n") else "\n" for line in nearby if line.endswith("\n")), "\n")
            replacement.extend(line.replace("\n", eol) for line in after[c:d])
        edits.append((start, end, replacement))
        cursor = end
    for start, end, replacement in reversed(edits):
        raw[start:end] = replacement
    return "".join(raw), len(edits)


def plan_clone(home: Path, name: str, *, dry_run: bool, backup: bool) -> tuple[dict, Path, Tree, Tree | None]:
    mods = home / "mods"
    src, dst = mods / name, mods / (name + CLONE_SUFFIX)
    entry = Path("main.js")
    # Herdr writes its API stubs into every installed mod; they are never cloned.
    source = without_generated(tree_entries(src))
    if source.get(entry) is None:
        raise Refused(f"{src / entry} not found (is --home right?)")
    original = read_raw(src / entry)
    text, report, sizes, unknown = patch_base(original, name)
    if name in CANONICAL_MODS:
        text, count = apply_canonical_overlay(text, name)
        report.append(("canonical overlay", f"{count} blocks", count))
    delta = changed_lines(original, text)
    if not delta:
        raise Refused("the patch changed nothing (rules matched but produced no difference)")
    ok, how = syntax_ok(text)
    if not ok:
        raise Refused(f"patched main.js does not parse ({how})")

    output = read_tree(src, source)
    output[entry] = (source[entry], text.encode("utf-8"))
    for extra_name, extra_text in EXTRA_FILES.get(name, {}).items():
        output[Path(extra_name)] = (0o644, extra_text.encode("utf-8"))
    # Helpers the shipped mod does not have: a probe the clone runs as a process.
    for extra_name, resource in PROBE_FILES.get(name, {}).items():
        output[Path(extra_name)] = (0o644, embedded_resource(resource))
    result = {"mod": name, "clone": dst.name, "rules": report, "sizes": sum(sizes.values()),
              "unknown": sorted(unknown), "bumps": name in SIZE_MODS, "delta": delta, "syntax": how}
    portable = tuple(PROBE_FILES.get(name, {}))
    return finish_plan(result, dst, output, dry_run=dry_run, backup=backup, portable=portable)


def finish_plan(result: dict, dst: Path, output: Tree, *, dry_run: bool, backup: bool,
                portable: tuple[str, ...] = ()) -> tuple[dict, Path, Tree, Tree | None]:
    previous = None
    if dst.exists() or dst.is_symlink():
        installed = tree_entries(dst)
        extra = sorted(set(installed) - set(output) - HERDR_GENERATED)
        kept = [path for path in extra if path.name.endswith(PRESERVED_SUFFIXES)]
        extra = [path for path in extra if path not in kept]
        if extra:
            raise Refused(f"the existing clone has files this run would drop ({', '.join(map(str, extra))}). "
                          "Update the script, or remove those files on purpose.")
        previous = read_tree(dst, without_generated(installed))
        # A rewrite keeps the clone's own Herdr-generated files byte for byte.
        for path in sorted(set(installed) & HERDR_GENERATED):
            output[path] = (installed[path], (dst / path).read_bytes())
        # ...and the repository's tests, which never leave the checkout.
        for path in kept:
            output[path] = (installed[path], (dst / path).read_bytes())
        # Keep an installed bundled resource when only its checkout newline style differs.
        # Other files, content changes and mode changes still require exact equality.
        for name in portable:
            path = Path(name)
            current, desired = previous.get(path), output.get(path)
            if (current is not None and desired is not None
                    and current[1].replace(b"\r\n", b"\n") == desired[1]):
                output[path] = current

    # Generated files are Herdr's, so they never decide whether a clone matches.
    planned = contents(without_generated(output))
    kind = "new" if previous is None else "same" if contents(previous) == planned else "refresh"
    state = {"new": "would create" if dry_run else "created",
             "same": "already matches (nothing written)",
             "refresh": "would refresh" if dry_run else "refreshed"}[kind]
    if kind == "refresh" and dry_run and backup:
        state += " · previous clone kept in mod-backups/"
    result.update(kind=kind, state=state)
    return result, dst, output, previous


def write_tree(root: Path, output: Tree) -> None:
    root.mkdir()
    for relative, content in output.items():
        target = root / relative
        if content is None:
            target.mkdir(parents=True, exist_ok=True)
        else:
            mode, payload = content
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
            try:
                target.chmod(mode)
            except OSError:
                pass  # A Windows drive may refuse POSIX modes; the bytes are what matter.


def backup_destination(backups: Path, clone: str) -> Path:
    prefix = f"{clone}.bak-{time.strftime('%Y%m%d-%H%M%S')}-"
    ordinals = [int(p.name[len(prefix):]) for p in backups.glob(prefix + "*")
                if re.fullmatch(r"[0-9]{8}", p.name[len(prefix):])]
    ordinal = max(ordinals, default=0) + 1
    if ordinal > 99999999:
        raise Refused(f"too many backups in one second for {clone}")
    return backups / f"{prefix}{ordinal:08d}"


def prune_backups(backups: Path, name: str, latest: Path, *, kind: str = "dirs") -> None:
    """Keep the two backups older than `latest` (three with it), pruning the rest.

    Clones back up as directories; a replaced asset back up as a single file (`kind="files"`).
    """
    pattern = re.compile(re.escape(name) + r"\.bak-[0-9]{8}-[0-9]{6}(?:-[0-9]{8})?")
    is_kind = (lambda p: p.is_file()) if kind == "files" else (lambda p: p.is_dir())
    siblings = [p for p in backups.iterdir() if p != latest and pattern.fullmatch(p.name)
                and not p.is_symlink() and is_kind(p)]
    # A renamed clone retains its old mtime. Use the backup timestamp and ordinal.
    for stale in sorted(siblings, key=lambda p: p.name)[:-2]:
        if kind == "files":
            stale.unlink()
        else:
            shutil.rmtree(stale, ignore_errors=True)


def preflight_backups(home: Path, changes: list, *, backup: bool) -> bool:
    backups = home / BACKUP_DIR_NAME
    needed = backup and any(previous is not None for _, _, _, previous in changes)
    if needed and (backups.is_symlink() or (backups.exists() and not backups.is_dir())):
        raise Refused(f"expected a real backup directory: {backups}")
    return needed


def install_plans(home: Path, plans: list, *, backup: bool) -> None:
    changes = [plan for plan in plans if plan[0]["kind"] != "same"]
    if not changes:
        return
    mods = home / "mods"
    backups = home / BACKUP_DIR_NAME
    needs_backups = preflight_backups(home, changes, backup=backup)
    stage = Path(tempfile.mkdtemp(prefix=".refresh-", dir=mods))
    installed, displaced, retained = [], [], []
    created_backup_dir = False
    preserve_stage = False
    try:
        for result, dst, output, previous in changes:
            write_tree(stage / dst.name, output)
        for _, dst, _, previous in changes:
            current = read_tree(dst, without_generated(tree_entries(dst))) if dst.exists() or dst.is_symlink() else None
            same = (current is None and previous is None) or (
                current is not None and previous is not None and contents(current) == contents(previous))
            if not same:
                raise Refused(f"clone changed since planning: {dst}")
        if needs_backups and not backups.exists():
            backups.mkdir()
            created_backup_dir = True
        for result, dst, _, previous in changes:
            if previous is not None:
                saved = (backup_destination(backups, dst.name) if backup else stage / f"{dst.name}.previous")
                if saved.exists() or saved.is_symlink():
                    raise Refused(f"backup already exists: {saved}")
                dst.rename(saved)
                displaced.append((dst, saved))
                if backup:
                    retained.append((dst.name, saved))
                    result["state"] += f" · previous kept as {saved.relative_to(home)}"
            (stage / dst.name).rename(dst)
            installed.append(dst)
    except (OSError, Refused) as error:
        rollback_errors = []
        for dst in reversed(installed):
            try:
                dst.rename(stage / dst.name)
            except OSError as exc:
                rollback_errors.append(f"{dst}: {exc}")
        for dst, saved in reversed(displaced):
            try:
                if dst.exists() or dst.is_symlink():
                    raise OSError("destination is occupied")
                saved.rename(dst)
            except OSError as exc:
                rollback_errors.append(f"restore {dst} from {saved}: {exc}")
        if created_backup_dir:
            try:
                backups.rmdir()
            except OSError:
                pass
        if rollback_errors:
            preserve_stage = True
            raise Refused(f"{error}; recovery incomplete (staging retained at {stage}): {'; '.join(rollback_errors)}") from error
        raise Refused(f"{error}; no selected clone was replaced") from error
    finally:
        if not preserve_stage:
            shutil.rmtree(stage, ignore_errors=True)
    # Trim backups only after every selected clone is committed.
    for clone, saved in retained:
        try:
            prune_backups(backups, clone, saved)
        except OSError as exc:
            print(f"warning: could not prune backups for {clone}: {exc}", file=sys.stderr)


def plan_asset(home: Path, relative: str, *, dry_run: bool, backup: bool, force: bool) -> dict:
    """Decide what a bundled asset needs, writing nothing.

    A file in place and different from the bundled copy is never overwritten by
    default: the plan refuses and `--force` is the explicit way to replace it.
    """
    target = home / relative
    if target.is_symlink():
        raise Refused(f"{target} is a link; not deciding what it points at")
    if target.exists() and not (target.is_file() and S_ISREG(target.stat().st_mode)):
        raise Refused(f"{target} is not a regular file")
    wanted = embedded_resource(relative)
    result: dict = {"asset": relative}
    if target.exists():
        if target.read_bytes() == wanted:
            result.update(kind="same", state="already matches (nothing written)")
        else:
            if not force:
                raise Refused(f"{target} differs from the bundled copy; nothing was written. "
                              "Run again with --force to replace it (hand-edited files are never "
                              "overwritten by default; the previous copy goes to "
                              f"{BACKUP_DIR_NAME}/)")
            result.update(kind="replace",
                          state="would replace · " + (f"previous kept in {BACKUP_DIR_NAME}/"
                                                      if backup else "no backup (--no-backup)"))
    else:
        result.update(kind="create", state="would create" if dry_run else "created")
    return result


def plan_external(home: Path, mod: str, *, dry_run: bool) -> list[dict]:
    """Decide, per file of an optional third-party mod, what each file needs. Writes nothing.

    The one planner behind every EXTERNAL_MODS row (the GitHub panel was the
    first; `better-files` now spans two files -- the preview bar's Edit button
    and the right-click menu's Edit entry -- because munza publishes both under
    the one mod)). Per file, the same three outcomes `plan_asset` weighs: the
    fix is already there (any marker) -> up to date; the upstream text is there
    in its expected count -> it is replaced; neither -> the file was
    restructured and is not ours to guess, so that whole file is left alone and
    the run reports a warning rather than failing. A file the installed mod
    does not ship is a warning for that file (older versions may carry fewer
    files), never a failed run: its siblings are still patched. A mod whose
    every file is missing is simply not installed.
    """
    spec = EXTERNAL_MODS[mod]
    noun: str = spec["noun"]
    files: tuple[tuple[Path, tuple], ...] = spec["files"]
    targets = [home / rel for rel, _patches in files]
    for target in targets:
        if target.is_symlink():
            raise Refused(f"{target} is a link; not deciding what it points at")
    if not any(target.exists() for target in targets):
        rel = str(files[0][0])
        return [{"asset": rel, "patches": [], "warnings": (), "kind": "absent",
                 "state": f"not installed (the {noun} is optional; nothing to do)"}]
    return [plan_external_file(home, rel, home / rel, patches, dry_run=dry_run)
            for rel, patches in files]


def plan_external_file(home: Path, rel: Path, target: Path, patches: tuple, *, dry_run: bool) -> dict:
    """One file of an optional external mod: already there, patched, or left alone.

    A file the installed mod does not carry (an older version may ship fewer
    files) is a warning for that file, never a failed run: the run keeps exit 0
    and the mod's other files still get their patches.
    """
    result: dict = {"asset": str(rel), "patches": [], "warnings": ()}
    if not target.exists():
        result.update(kind="missing",
                      state="absent in the installed mod (nothing written)")
        result["warnings"] = (
            f"{rel} is not in the installed mod (older versions may ship fewer files); "
            "nothing was patched there",)
        return result
    if not (target.is_file() and S_ISREG(target.stat().st_mode)):
        raise Refused(f"{target} is not a regular file")
    text = read_raw(target)
    eol = "\r\n" if "\r\n" in text else "\n"
    changed: list[str] = []
    unknown: list[str] = []
    for patch in patches:
        if isinstance(patch, HerdrImportPatch):
            text, outcome = herdr_import_add(text, patch.import_name)
            if outcome == "already":
                result["patches"].append((patch.name, "already there"))
            elif outcome == "added":
                changed.append(patch.name)
                result["patches"].append((patch.name, "would apply" if dry_run else "applied"))
            else:
                unknown.append(patch.name)
                result["patches"].append((patch.name, "shape changed"))
            continue
        name, search, replace, expected, markers = patch
        if any(marker in text for marker in markers):
            result["patches"].append((name, "already there"))
            continue
        search = _text(search, eol)
        found = text.count(search)
        if expected == ANY:
            applicable = found > 0
        else:
            applicable = found == expected
        if applicable:
            text = text.replace(search, _text(replace, eol))
            changed.append(name)
            result["patches"].append((name, "would apply" if dry_run else "applied"))
        else:
            unknown.append(name)
            result["patches"].append((name, "shape changed"))
    result["warnings"] = tuple(
        f"patch {name!r} no longer matches {rel} (upstream changed its shape); "
        "the file is left alone and nothing was written"
        for name in unknown)
    if unknown:
        result.update(kind="unknown", state="left as is (unknown shape; nothing written)")
        return result
    if not changed:
        result.update(kind="same", state="up to date (nothing written)")
        return result
    ok, how = syntax_ok(text)
    if not ok:
        raise Refused(f"the patched {target.name} does not parse ({how}); nothing was written")
    result["data"] = text.encode("utf-8")
    result.update(kind="patch",
                  state="would patch · previous kept in " + BACKUP_DIR_NAME + "/"
                  if dry_run else "patch · " + BACKUP_DIR_NAME + "/ keeps the previous copy")
    return result


def preflight_asset_backups(home: Path, plans: list[dict], *, backup: bool) -> None:
    """Same check the clones do, so a dry run already reports a broken backups directory."""
    if not backup or not any(plan["kind"] in ("replace", "patch") for plan in plans):
        return
    backups = home / BACKUP_DIR_NAME
    if backups.is_symlink() or (backups.exists() and not backups.is_dir()):
        raise Refused(f"expected a real backup directory: {backups}")


def write_asset(target: Path, data: bytes) -> None:
    """Write through a temp file in the same directory; the rename is the commit."""
    handle, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".refresh-tmp", dir=target.parent)
    temp = Path(temp_name)
    try:
        with os.fdopen(handle, "wb") as fh:
            fh.write(data)
        try:
            temp.chmod(0o644)
        except OSError:
            pass  # A Windows drive may refuse POSIX modes; the bytes are what matter.
        os.replace(temp, target)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


def install_assets(home: Path, plans: list, *, backup: bool) -> None:
    """Apply the asset (or github-patch) plans one file at a time; the first failure stops the run.

    Single files commit atomically, so a failed asset leaves the previous content
    (moved back from the backup) exactly as it was.
    """
    pending = [plan for plan in plans if plan["kind"] not in ("same", "absent", "unknown", "missing")]
    if not pending:
        return
    backups = home / BACKUP_DIR_NAME
    for plan in pending:
        target = home / plan["asset"]
        saved: Path | None = None
        made_backups = False
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            if plan["kind"] in ("replace", "patch") and backup:
                if not backups.exists():
                    backups.mkdir()
                    made_backups = True
                saved = backup_destination(backups, Path(plan["asset"]).name)
                if saved.exists() or saved.is_symlink():
                    raise Refused(f"backup already exists: {saved}")
                target.rename(saved)
            write_asset(target, plan.get("data") if "data" in plan else embedded_resource(plan["asset"]))
            if saved is not None:
                word = "replaced" if plan["kind"] == "replace" else "patched"
                plan["state"] = word if not backup \
                    else f"{word} · previous kept as {saved.relative_to(home)}"
                try:
                    prune_backups(backups, Path(plan["asset"]).name, saved, kind="files")
                except OSError as exc:
                    print(f"warning: could not prune backups for {plan['asset']}: {exc}", file=sys.stderr)
        except (OSError, Refused) as error:
            if saved is not None and not target.exists():
                try:
                    saved.rename(target)
                except OSError as recover:
                    raise Refused(f"{error}; recovery incomplete (previous kept at {saved}): {recover}") from error
                if made_backups:
                    try:
                        backups.rmdir()
                    except OSError:
                        pass  # leave it rather than delete something we cannot empty
            raise Refused(f"{error}; nothing about {plan['asset']} changed") from error


def migrate_stray_backups(home: Path, apply: bool = True) -> list[str]:
    """Earlier versions of this script left backups inside mods/; move them out."""
    mods = home / "mods"
    moved: list[str] = []
    backups = home / BACKUP_DIR_NAME
    for entry in sorted(mods.iterdir()):
        if entry.is_dir() and BACKUP_RE.search(entry.name):
            if apply:
                backups.mkdir(exist_ok=True)
                target = backups / entry.name
                if target.exists():
                    shutil.rmtree(target)
                shutil.move(str(entry), str(target))
            moved.append(entry.name)
    return moved


def check_layout(home: Path, installed: bool = False) -> list[str]:
    """The clones only reach the screen through the layout that names them."""
    layout = home / "layouts" / "my-green.json"
    if not layout.is_file():
        if installed:
            return []  # this run just wrote it (or reports it as would create)
        return ["  note: layouts/my-green.json not found (this script installs it with its "
                "plain run or --only layout); the clones are only used by that layout"]
    try:
        import json

        data = json.loads(read_raw(layout))
    except Exception as exc:  # noqa: BLE001 - report, never fail the run
        return [f"  note: could not read layouts/my-green.json ({exc})"]

    expected = {
        "brand": "workspace-chrome" + CLONE_SUFFIX,
        "spaces": "spaces" + CLONE_SUFFIX,
        "agents": "agents" + CLONE_SUFFIX,
        "sidebar-footer": "workspace-chrome" + CLONE_SUFFIX,
        "tabs": "tabs" + CLONE_SUFFIX,
        "status": "workspace-status" + CLONE_SUFFIX,
    }
    seen: dict[str, str] = {}

    def walk(node: object) -> None:
        if not isinstance(node, dict):
            return
        node_id = node.get("id")
        content = node.get("content")
        if node_id in expected and isinstance(content, dict) and "mod" in content:
            seen[node_id] = content["mod"]
        for child in node.get("children") or []:
            walk(child)

    walk(data)
    problems = [
        f"  warn: layout node {node_id!r} uses {seen.get(node_id)!r}, expected {want!r}"
        for node_id, want in expected.items()
        if seen.get(node_id) != want
    ]
    return problems or ["  layout my-green.json points every patched block at its clone"]


def main() -> int:
    home_default = os.environ.get("HERDR_APP_HOME") or str(Path.home() / ".config" / "herdr-app")
    parser = argparse.ArgumentParser(description="Re-clone and re-patch the Herdr sidebar mods, and install the bundled layout, themes, settings, editor and preview mod.")
    parser.add_argument("--home", default=home_default, help=f"Herdr app home (default: {home_default})")
    parser.add_argument("--dry-run", action="store_true", help="report what would change, write nothing")
    parser.add_argument("--no-backup", action="store_true", help="do not keep the previous clone, asset or patched file")
    parser.add_argument("--force", action="store_true", help="replace the bundled assets that differ "
                        "(their previous file moves into mod-backups/ first; hand edits are never "
                        "overwritten without it)")
    parser.add_argument("--no-color", action="store_true", help="plain text (also honours NO_COLOR and pipes)")
    parser.add_argument("--only", action="append", choices=sorted({*RULES, *CANONICAL_MODS, *ASSET_GROUPS, *EXTERNAL_MODS}),
                        help="refresh just this mod or asset group (layout, themes, settings, editor, "
                        "preview); github re-applies its patches to the downloaded panel and "
                        "better-files adds its Edit and Ver button and menu entries (repeatable)")
    args = parser.parse_args()

    global COLOR
    COLOR = not args.no_color and not os.environ.get("NO_COLOR") and sys.stdout.isatty()

    home = Path(args.home).expanduser()
    if args.only:
        names = list(dict.fromkeys(args.only))
    else:
        # `agents` is a RULES group and a canonical overlay mod at once: dedupe by name, or
        # the same clone is planned twice and the second staged copy hits File exists (17).
        names = list(dict.fromkeys([*RULES, *CANONICAL_MODS, *ASSET_GROUPS, *EXTERNAL_MODS]))
    external_names = [name for name in names if name in EXTERNAL_MODS]
    mod_names = [name for name in names if name not in ASSET_GROUPS and name not in EXTERNAL_MODS]
    want_github = "github" in names
    # The clones re-patch the mods Herdr keeps in mods/, and the optional external
    # patches run there too; so that directory must be there for them. A run that only
    # asks for bundled asset groups (layout, themes, settings, editor, preview) works on
    # a clean home too: nothing is cloned, and install_assets creates mods/editor-green/
    # and mods/preview-green/ itself.
    if (mod_names or external_names) and ((home / "mods").is_symlink() or not (home / "mods").is_dir()):
        print(f"{red('error')} {home / 'mods'} not found. Pass --home with the Herdr app home.", file=sys.stderr)
        return 2

    total = sum(len(v) for v in RULES.values())
    print(f"{bold('herdr mod refresh')} {dim('v' + VERSION)}")
    print(field("home", str(home)))
    print(field("script", f"{total} rules \u00b7 {len(ASSETS)} bundled assets \u00b7 "
                          f"{', '.join(sorted(set(RULES) | CANONICAL_MODS))} \u00b7 "
                          f"external patches {', '.join(sorted(EXTERNAL_MODS))}"))
    if args.dry_run:
        print(field("mode", yellow("dry run \u2014 nothing will be written")))
    print()

    asset_rels = list(dict.fromkeys(rel for group in names if group in ASSET_GROUPS
                                    for rel in ASSET_GROUPS[group]))
    plans: list = []
    failures: list[tuple[str, str]] = []
    for name in mod_names:
        try:
            options = dict(dry_run=args.dry_run, backup=not args.no_backup)
            plans.append(plan_clone(home, name, **options))
        except (Refused, OSError, ValueError) as exc:
            failures.append((name, str(exc)))

    if not failures:
        try:
            changes = [plan for plan in plans if plan[0]["kind"] != "same"]
            preflight_backups(home, changes, backup=not args.no_backup)
            if not args.dry_run:
                install_plans(home, plans, backup=not args.no_backup)
        except (Refused, OSError) as exc:
            failures.append(("transaction", str(exc)))

    # The optional third-party mods, in place on their installed files: like the
    # bundled assets these are single-file atomics, independent of the clone
    # transaction -- a refused clone does not leave them unwritten, only a failure
    # here stops theirs.
    external_plans: list[tuple[str, list[dict]]] = []
    external_warnings: list[tuple[str, str]] = []
    for name in external_names:
        try:
            file_plans = plan_external(home, name, dry_run=args.dry_run)
            external_plans.append((name, file_plans))
            for plan in file_plans:
                external_warnings.extend((plan["asset"], w) for w in plan.get("warnings", ()))
                # Same guard as the clones: if any clone refused, the home is left as it
                # was instead of half-updated. A single patch on its own (--only) still
                # installs, because then no clone can fail. The report has to say so:
                # claiming "patched" while skipping the write is what this marks blocked.
                writable = plan["kind"] not in ("same", "absent", "unknown", "missing")
                if writable and failures and not args.dry_run:
                    plan["blocked"] = True
                    plan["state"] = "blocked (nothing written; a clone refused, re-run when it applies)"
                if not failures and not args.dry_run and writable:
                    preflight_asset_backups(home, [plan], backup=not args.no_backup)
                    install_assets(home, [plan], backup=not args.no_backup)
        except (Refused, OSError) as exc:
            failures.append((name, str(exc)))

    asset_plans: list = []
    asset_failures: list[tuple[str, str]] = []
    for relative in asset_rels:
        try:
            asset_plans.append(plan_asset(home, relative, dry_run=args.dry_run,
                                          backup=not args.no_backup, force=args.force))
        except (Refused, OSError) as exc:
            asset_failures.append((relative, str(exc)))

    try:
        preflight_asset_backups(home, asset_plans, backup=not args.no_backup)
        if not args.dry_run:
            install_assets(home, asset_plans, backup=not args.no_backup)
    except (Refused, OSError) as exc:
        asset_failures.append(("assets", str(exc)))

    results = [plan[0] for plan in plans]
    # A refusal rolls back the whole transaction, so in apply mode nothing was written: say so
    # rather than claim a refresh that did not happen. The pending work still belongs in the
    # report either way, or the summary claims nothing needs refreshing.
    if failures and not args.dry_run:
        for r in results:
            if r["kind"] == "refresh":
                r["state"] = "blocked (nothing written)"

    for r in results:
        show_mod(r)
    for _name, file_plans in external_plans:
        for r in file_plans:
            show_asset(r)
    for r in asset_plans:
        show_asset(r)
    for name, message in failures + asset_failures:
        show_failure(name, message)
    for name, message in external_warnings:
        show_warning(name, message)

    layout_installed = any(plan["asset"] == ASSET_GROUPS["layout"][0] and plan["kind"] == "create"
                           for plan in asset_plans)
    for note in check_layout(home, installed=layout_installed):
        print(f"  {dim('check')} {note.strip().removeprefix('layout ')}")
    print()

    kinds = [r["kind"] for r in results]

    def who(*ks: str) -> str:
        return ", ".join(r["mod"] for r, k in zip(results, kinds) if k in ks) or "-"

    refreshed = "would refresh" if args.dry_run else "pending" if failures else "refreshed"
    asset_words = ("would create", "would replace") if args.dry_run else ("created", "replaced")
    asset_kinds = [plan["kind"] for plan in asset_plans]
    print(f"  {bold('summary')}")
    print(f"    {green(refreshed.ljust(15))} {str(kinds.count('refresh')).ljust(2)} {dim(who('refresh'))}")
    print(f"    {dim('already matches'.ljust(15))} {str(kinds.count('same')).ljust(2)} {dim(who('same'))}")
    print(f"    {(cyan if kinds.count('new') else dim)('new'.ljust(15))} {str(kinds.count('new')).ljust(2)} {dim(who('new'))}")
    print(f"    {(red if failures else dim)('refused'.ljust(15))} {str(len(failures)).ljust(2)} {dim(', '.join(n for n, _ in failures) or '-')}")
    if asset_rels:
        label = f"{asset_words[0]} {asset_kinds.count('create')} · " \
                f"{asset_words[1]} {asset_kinds.count('replace')} · " \
                f"up to date {asset_kinds.count('same')} · " \
                f"{red('not replaced ' + str(len(asset_failures))) if asset_failures else dim('not replaced 0')}"
        print(f"    {(red if asset_failures else cyan)('assets'.ljust(15))} {str(len(asset_rels)).ljust(2)} {label}")
    if external_plans:
        for name, file_plans in external_plans:
            for plan in file_plans:
                kind = plan["kind"]
                word = {"patch": "blocked" if plan.get("blocked") else "patched" if not args.dry_run else "would patch",
                        "same": "up to date", "absent": "not installed",
                        "missing": "absent file", "unknown": "left as is"}[kind]
                mark = yellow if kind in ("unknown", "missing") else cyan
                print(f"    {mark(name.ljust(15))} {word.ljust(15)} {plan['asset']} · "
                      f"{len(plan['patches'])} patches · {len(plan['warnings'])} warning(s)")
    print()
    print(f"  {dim('next')} herdr-app check <home>/mods/<name>{CLONE_SUFFIX} {dim(chr(183))} Herdr hot-reloads mods, no restart")
    return 1 if failures or asset_failures else 0


if __name__ == "__main__":
    sys.exit(main())
