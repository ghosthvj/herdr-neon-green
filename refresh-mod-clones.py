#!/usr/bin/env python3
"""Refresh the cloned Herdr mods that put the sidebar on `--surface`.

Herdr replaces `mods/agents`, `mods/spaces` and `mods/workspace-chrome` on every
start and on every app update. The `-green` clones are user files and survive, but
they stop tracking upstream. This script re-copies each clone from the current
shipped mod and re-applies the small, documented patch.

    python refresh-mod-clones.py                 # use $HERDR_APP_HOME or ~/.config/herdr-app
    python refresh-mod-clones.py --home PATH     # explicit home
    python refresh-mod-clones.py --dry-run       # report only, write nothing

Exit codes: 0 all clones refreshed, 1 something was refused, 2 bad usage.

Safety rules:
  * A mod is only written when every rule matched exactly the expected number of
    times. An upstream refactor makes the script refuse instead of producing a
    clone that silently does nothing.
  * The old clone is kept in `<home>/mod-backups/`, never inside `mods/`: a folder
    with `main.js` and `mod.json` there is a mod Herdr would list. The three most
    recent backups per clone are kept and older ones are pruned.
  * Line endings are preserved (the shipped mods are CRLF); the file is read and
    written as raw text, never re-encoded.
  * `installed.json` and the shipped mods are never touched; the layout and theme
    files are never touched.
"""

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

RULES: dict[str, list[tuple[str, str, int]]] = {
    "agents": [
        (".bg(t.selected)", ".bg(t.raised)", 1),
        (".bg(t.chrome)", ".bg(t.surface)", 1),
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
        (".bg(t.chrome)", ".bg(t.surface)", 1),
        ("border_color(t.chrome)", "border_color(t.surface)", 1),
        (".bg(t.selected)", ".bg(t.raised)", 2),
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
        (".bg(t.chrome)", ".bg(t.surface)", 2),
    ],
    # Adds the Issues button after Changes and before the window controls, and lets the
    # panel survive the mod's own state sync, gated on the layout having the block.
    "tabs": [
        (
            'const enabled = shared("workspace.panels") ?? ["files", "changes"];',
            'const enabled = shared("workspace.panels") ?? ["files", "changes"];{{eol}}'
            '  // The Issues panel lives in our layout; toggling it needs it in this list, and gating on{{eol}}'
            '  // the layout keeps shared.json untouched.{{eol}}'
            '  if (find(root, "issues") && !enabled.includes("issues")) enabled.push("issues");',
            1,
        ),
        (
            '.child(panelButton("changes", "Changes", "mods/changes/changes.svg")))',
            '.child(panelButton("changes", "Changes", "mods/changes/changes.svg"))){{eol}}'
            '      .when(Boolean(find(root, "issues")), el => el.child(panelButton("issues", "Issues", "mods/tabs-green/issues.svg")))',
            1,
        ),
    ],
}

# Only the sidebar mods get the +2px text bump; the tab bar keeps upstream's sizes.
SIZE_MODS = {"agents", "spaces", "workspace-chrome"}

# Files the clone needs that the shipped mod does not have. Written into the clone on
# every refresh so a re-clone never leaves the Issues button without its glyph.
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
    "tabs": {
        "issues.svg": (
            '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
            'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            'stroke-linejoin="round">\n  <circle cx="12" cy="12" r="10"/>\n'
            '  <circle cx="12" cy="12" r="1" fill="currentColor"/>\n</svg>\n'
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

# Bump on every change: a stale copy silently regenerates older clones, which is how
# the rose and the sort modes disappeared once. Compare it in the header before trusting a run.
VERSION = "1.12"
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
    if r["mod"] == "activity":
        print(f"    {dim('package')} {len(ACTIVITY_FILES)} runtime files · {r['syntax']} {green('ok')}")
        print(f"    {dim('state')} {r['state']}")
        return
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


class Refused(Exception):
    """A rule did not match upstream; the clone must not be written."""


def read_raw(path: Path) -> str:
    """Read text without touching line endings (the shipped mods are CRLF)."""
    with open(path, encoding="utf-8", newline="") as fh:
        return fh.read()


def write_raw(path: Path, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def _text(value, eol: str) -> str:
    """A rule side is either a string (with optional {{eol}}) or a list of lines."""
    if isinstance(value, list):
        return eol.join(value)
    return value.replace("{{eol}}", eol)


def apply_rules(text: str, rules: list[tuple[str, str, int]], name: str, *, eol: str | None = None) -> tuple[str, list[str]]:
    report: list[str] = []
    if eol is None:
        eol = "\r\n" if "\r\n" in text else "\n"
    for search, replace, expected in rules:
        replace = _text(replace, eol)
        search = _text(search, eol)
        found = text.count(search)
        if found != expected:
            raise Refused(
                f"expected {expected} of {search!r}, found {found} "
                f"(upstream changed; update RULES before re-cloning)"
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
        b"eNqdWUtzI7cRvutXYKe27BkvOXrYu7Yly6q1Uyk7lWRdtU4OUWQuOAOS8M6DNQBFyjLvOeeQe/5afkm+bmBmMCS1kl0ur0ig0d3o59egLpd1Y8W9"
        b"+LtW65HI9e1ImNv5SOhSzpXYillTlyKaL1d6/F7b6OJItycWk1mhNiPxNmvqovhOVnmxc2AqjQpPmKXMlBmJpazoT7OqRqJequrNrWoKeTcSdqFK"
        b"NRJrXeU1tDEL2ah8JLBXryy+K2t1NTedlIVq8gYSjmarKrO6rsQMR+OqzsFF54m4PxJCzwSvXKU6F5eXl7zRKLtqKkHrF6CZ1Y2Is7oyVmQLXeSi"
        b"ngl3hr82qhJXV+L6xnEUwpHO6lUFlk4oE7LUCyYhsUzQCeNvtLnF/60Cq6K4ONoeHakNGylXM7kqoEUhjRE/yqkRamNVlRv2kLtQpW3camIX2qTL"
        b"RhmjSBXHr9sw7Bush05KK7WOvZa2uYNjHBN4pTCg/dPbN3/Ft8aouKgzWby1dYNgSOfKfm9VGUeOMkrIJtH9Nkou4JFM2myxx+t+e8HXdfZ4Fm7+"
        b"+quwd0sFS4erz+CgqJ7+rDIbEcnrppF3qTb8Nw4ok2RfVHDxtV4qWhQyy87FCYLHqqXhT9LyH1iYPoitcwn+OT4WbyolrJyKpWrEeqFUgTDAvVLx"
        b"Wth6lS2WErHRCFPWtV2MnXkRkqKsV0YhQMlRpazuHDdTSlhf3arKGmY5VwZuV+dCIrjJ305PcKwh2HGFH1mmiOUUYe84nb0Uy01C5NhRhsmhJy4j"
        b"irqag7Xj9F7hlmJek06yu8mrE5ymiztmZY3gJQ7QDP4/PTkRpRGmFkpCLBRbmxSUfP9YtZFGDlRprgorJ7izMu3Gga30LqH03l0UX8PeiBnoRTF7"
        b"G4lz96VCkEc+JNvccN+2Qb6Rl3vvjmCmNVb+IC1Cuu5CGhf8YYHKAyPNkDlCNo2+hY2r4k5IeKe+xVYs4abszdveq7rKilWu8oScs5RwZ8sN3oEp"
        b"KVuNlQ08KQUyqPVlGhiHmU2WJJ0rTcQHVM6RTNqOhUmlhRnOXp7QmrcPLPMJ7WSZ+EqcJOINx3+KEqDnVYxSuR/GYuuvywwviXv3HWxeXPa8LwIT"
        b"VorLBExIfOALhMa5ODvpa9ZfpF2kqDsxM0qgEJ8JLkCJg2WETTJwlZM8vhTMwqnueHzCPFoqFv3iRfuV2QUXCOLmSRHTpu6PC2SQzhW3l0JoA+VK"
        b"VU4VeghnAbefc59DlCAc6YgoGJD3Pjao/rXOlGMYZ0VNVRVW0WQ5JItYUP5XKkEyofRT8yJGiBCipY+gbFRWN6gD2lJsmLsq+4E0ilmG637FSEzr"
        b"HB1PVXJaqDzMsWdMRwZ/xqRDI3s3cuTzdrrQeU79iWs/zEOMr2B3S1F/dRW0BOLOzKkTUqF1yUQrfS771qYb9kpPwQGNBqbQ7VpfisG+aHlf+MqM"
        b"akgmCbuSv2Ls+H/0kXjWa6QrMajvvU5dAUAn4vgN6K7b8zftZQEgZEXKe+OmPrUR0nwefavldD5QzSnHh8k6MHKogti91T3LGcEoVhfnQR0SLyg5"
        b"fGfZZQ2WHOKRQzWpUQX1OspxVIvsPeKbLzYmP2KZccW5uxJyfngWAcwndd4ei5hoGwiGjdTgFAJGHToVnAkjrq/C7d9tWxn/Rjcn1IYDbFE0VeqA"
        b"MbXIulSW04wVWNdVwgBP1IBXuKlVSNHqY4tq6pKuL6ShnYdNJtxJQ0dRKAUO+Grgq5Q9lOzc6sEY3e4oshtml21shPweIO3L2gBKmR0oNXKgy9gG"
        b"yujZDtDpqhxwaK6aeIhCXZqi1LUN0OdKmJQmTlJGqUtx+bVY+uowpEcsVS39VWoJejLmDYl8Vbl01Mzye6i0iQlpgDNV5kO8OcZd56GD147mhiB5"
        b"UJpaqr40tSsohl703h7L76NkeO6yE31xaJ/PgsjxDiuUl/b1JbXjAEr7PxNbTzQ5cHDZAVaxNWwt4gkqfgb9YJxsk9LqZNnUSzmXNK8MXTZdWVuT"
        b"D2LNU8+U+oTkwYYZYDqDH3WO7QT99RcVn72CXzGFTSo0pdh9JhKoZiYZYCdFS/rzylgEVb/Q0CSi8hinLfroJKuLuoltmusySRcASE1sSKBJp3Ms"
        b"88oOKSYmNWc+SeLtltbVhHHwBNMblRs1o7pGd05oLyt09j7293GDVcyXHBgBiJnapfH9zQxNRDcjA2WYtNgmw7ZFJ8ifnscg5jlEET0Z9RqUiyUA"
        b"RT1vZIlmOVdUmBHuj57syqQX6Fh4Za9alkMiubJ1CX9ngnhUsmxjvFkp0iQ+/slO/5m/eH4MGxsbO5qEoj5u6Un+TFIlxYHjn/apkx3NaJFM0cm+"
        b"8ipabQv60+gyZhmdGfgIFqIfVVPqShaEthz7ITT3s78Lxncwz/j5PRln+w7hE599maTLTXx6kqRzuYw/7+Pt873QDIOX44vD+vQs/SLpmg8azWsq"
        b"faQdNRb0jpUReU0zDOcmI/QK00tTaGA0cleG78uVWXDH8clMEw/1v45xigmnirX4qq0AwGMFuRyoCvFKqkyyhcR4Fcf8rUvl+6fUBEp4THJUzqkl"
        b"J/2N0ikAIu5/mvhPPq2yDrYJ63fgAYtcadBNE8rGAUkjtWEU05MESTog7fOVycsVyl+g0ENJH5Aczu44NMrhCrf7RqEv/LjEBQHKrgitIb7P3NDI"
        b"+N75u4MpnLSMbA5ptFr2+gyqQgBo6cHocqDKxcOPJ30j4HMMMghdI/e6BR1oS0Nlp6trcUR3k1Ih19Rlzj06pr4a9M0NabtpX6a4wBB63IFjPYQj"
        b"YQFiDE3Tg7WHndbo+YKtNHmC24KnufgeczOhxVJVK5x/jwsQdqyXq2VED3a5XdAYiQGVmGBAvac0dLMaCDAGz5U9DzQedeNYC/+39N+OhzlBv6nr"
        b"Qskq7uqUzhhMdrnqWonfRn1DOF3RK2a3xAdcxzz9bKeRuUxAUvCL5wNHwjxw0lwvLuVmso5PP0epQzGvMiDQuG1tWfpLXVPpvhLvnt9TNG/FP97R"
        b"yMHleueSWerrGr8brOsGJp5He5ekW0VwhTkmErbd2KX+sVnqqlJNCpKo1fzsQIVtL+5lgBQH4y8xzT+i1BQQ9r1/zBju5GC/r6szESvyqu8Bn3IZ"
        b"s9cth5tDYvfKcciReg6P5kHX2YcxTwIjT8qDLvFY6KGStOcc6rTHTL7jjq5Nb0NU09Q1oXg3n8UIbXrHmMqmfVum/ZGI/GoEAhr/3TN58Oz1hiYr"
        b"eYuQQ2MoDD9RSJFj4pirfFzJpsGg1LKmDjlV7omSmib6HDdLx9VjUZMGWhZUPMwPMvcT0xpwp5AWnaV0YVDKrDYRFcm1Qxl8Bdqh+OONZ+t0hkKK"
        b"jqlURQt0NQIjcjbT2cSJ8OFw5R6SkGPAEqhZRLpDeX1yg3L56rNEHHe/DiBCKPHEGBOFu+tV/0ZCr13dKjkFd9gQ8DvpovAcw3voHPecNPSEG5oT"
        b"94pzaM9N7wPo6l8jQH2dpmnsftyIoy6P0/BZ/Tqa6ULRYBg5BGKim+Sm8/SfOVLGiGx623Iv4HlN78YC9Yxm6+/op5GPjejYozCrmUJbxTTovBr8"
        b"6KH5F4/rSBuzclI5A7W9i26GE3hwU+pV5NK9ZxZsJN3jC6GwuMPN2+CJ/kkPY3ue+ObQkMTVen8cYDrnP1J08F6GhcFLmftl6EM41zn2+X2Hc18x"
        b"zv3CwdyXw1K7g3P7iauvdSHe5aJYVwzVuun1AVznyX4vovtQZRwAB18i9wAVhQGZ+ze+KTGI+V1vX77O/saXr0FZ3mnnB6ZPX5B3Hc9DAJUs6va6"
        b"Qrc/6aabZREPaqILhE/3nM/W7zC8A/zTPfDfIv79cXof3h5Erj1y4unFDSX+Rxx+nKEz7Y86HamzRBjo1Ov8T1uRD+rT8PaL1h471/SXpyibFfV6"
        b"svE6oNYS9mjgYL8SB9PTMOY+OHPtPcz8njFsgC/bX3dj955V4gZ0Ntk1j+uGzjKVosiLXnTeOISTQTT+MFZ+iZa2UBQ+5+Ll6RnNh51QRkF7ZdW3"
        b"hAPIt6+Lcd83/th+YETCy/yvQySPCmvbziPiWjLI+bb/yCL9Vvv3oNwW24cN1Deh5BHJfa/6vvvEcmnEGs8JYBw7midL7preY7I7Qhx6HXxm+e2m"
        b"16H9elALYCiPtPYEtjGHvNMlEoFiZwdwOawGyOXGnf76x9gZ4+AAfb6iKSf637/+3UUuV1THJO3EHBh2OlXk5omqvOtVeX6/TtuDNAwR6dj/XsA/"
        b"57GuchNtSdt3O9r+57+HtW01+YC2bkZwB36z8fbBOyv0KMT/NDmkrpscWvS/Pdoe/R8RHiXC"
    ),
    'mods/activity-green/main.js': (
        b"eNqFVcGO2zYQvfsrZoUiIAFHiYMUKBC4Rlq0QdJjFgFy0lLSyGJCiQZJ2esu/F2558syJEWt5GbRiykOZ968mXmkZXfQxsEDfJJ4WkMtj3CBxugO"
        b"sv1hkM+/Spe9WcnkdSwahfdraMO6dC2Fxblvo6vBYr0G2woT1oOo0K7BoelkL5T/bLHDCaZFU5s5xNs/b99/en/7ufjnr8/rBPi2cvIo3XkKy190"
        b"ukaVf7EUu8L7EFxjIwbloFLCWphi8N5hX9tQLjysAAxt0TAeNgCV7q0DB9tIjfE3M3Mnqlb2SIexFMbzRvY1CzvY/h7NufDJkO/y0X8OYbDSpiaE"
        b"q2JYbBKbV8zXKeNUO+Oz9jG+YOekU54bc1Qk93RomkTRbwsr/0W2eUWEdU877GSpVZ1OK620YY4ODe6NHvqa55SYHALWPEuNTkj1v2kWsN3g8GlE"
        b"i9QD3XtIJUpUazgKNWCAjnoj9L04sF8nCF9pdObJFnmxGLrAL3V9JvAJ6nDPNq9pOQeiHpi2MUA2wG7iiJIgIMQvk2R/+2mAoGl22iG8w963/mOL"
        b"SlE51vpynKZPBOnIcRxyniVmF0BlcUoRiVL4AY318ootYdnHoRR7QrfZGu5+eYjURoFdIi7ejZhAIjHAItYD9KIj3VgnXFjwQEl1Mwowlw47+1gj"
        b"pORjoe2877/x6F5UxMTflSkIIDUmSMDHFBv6IH0WJ/aSZGCGviIGLI3Js+I/A4idDXSX56cWe/aH1gpFz0Idz57Fem6221ift9zEWNiSMaOsvez3"
        b"2eQarORgnDdzukVGn7zAaLlmgAfO+dTTy39VMLbqkeVon6Z2q2u9GJgjg93ltabHY7eDlxd4AdeHTjuhxlPveMefTvBBl0tFfCHDLh/LHkHS7vs3"
        b"uPZDP8nkFjZ3kzLDr0E3mP7xzsiaZUnFz/cGsc947i970QxKjRNv/cTD60EP1Ya+9RFNo/SpaGVd0xRTQXm5p1ehFNXX9NiURA5N0M74md6OuH36"
        b"nVotOjTptmWvX01XfaneKNOeWvyYrWSbJzPP35wsvdekoavUP++VrYxWKru6G6FTU3fORfQqhWfn/8sIQJ3E2WYpu1dfnNBldVn9AJLLe2Q="
    ),
    'mods/activity-green/model.js': (
        b"eNp1UV1r4zAQfM+v2MBRS1DUr9Ae13NNOO4hHPSlpaWE0Lr2OhE4qyDJaUPb/96Vbbm5hz4YrXZ2dmZkfN0Y66Ew5DxM/9zO7ma3D4///j5ACgmh"
        b"IZUXXm+136ntSXI5GmFHqBriviGoTNE4LKf9lNg0z7Uu8oAdQvjagUPwaNea8tpJeBtBL5iXpUXnWKudypRbmReCLIv3yLpkiq5AjFnx/R32RDK1"
        b"zouVJoRxmkIH+90GTTVsD0DivNW0TAI87gHlfG69u9d+JZ5+vBn6OHqSEiz6xhJQU7eyndNohK0OSVSlqRQe0ivwaojCYrE+OGCARTy27aTWW0zk"
        b"11KLhbElr9zLoxwz+eTw837PYkg/uAgpenYop9bmO6Vde4oOUBtduu/iBIx150opwhe4QS/mcbmqjMWlNQ2VWVjy9e/CbcGpa24IrkPy62b9jJa1"
        b"Z+Rx2fVlSB7wKziO5e8UTk8mF5OfZ+eTCynbTL21YEbVSEu/2mMMrfB0e5FiO07hFu1OiNaolsFS6+x/0lwvJGTxwX/1r/Ex+gSnegD+"
    ),
    'mods/activity-green/mod.json': (
        b"eNqrVlAqyElMTlWyUlDKy89LVVKo5QIAQFgF2g=="
    ),
    'mods/activity-green/activity.svg': (
        b"eNpVzsEKgzAQBNB7v2LZuybGQKEYD+25HyGamrTprsRo/Pzag4XCHIbHHKaZ1xG2d6DZoEtpugiRcy5zXXIchZJSin2BsHqbr7wZlCBB6T0IDx+C"
        b"QWKyCHOK/LIG+yVGS+nGgeOhRfZDcgbVD4In23eTwcgLDX/8ZE+Ht83UJQeDwXsNlXI61MUZNFQa9uI0irb53mtPH4+QP5E="
    ),
}
# END GENERATED REFRESH BUNDLE

CANONICAL_MODS = {"agents", "tabs"}
# Herdr writes these into each installed mod for its own API; never clone or drop them.
HERDR_GENERATED = {Path("gpui-kit.d.ts"), Path("herdr.d.ts"), Path("jsconfig.json")}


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
    text, report = apply_rules(original, RULES[name], name, eol=preferred if name in CANONICAL_MODS else None)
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
    if name == 'agents' and name in CANONICAL_MODS:
        helper = Path("activity-probe.js")
        output[helper] = (0o644, embedded_resource("mods/agents-green/activity-probe.js"))
    result = {"mod": name, "clone": dst.name, "rules": report, "sizes": sum(sizes.values()),
              "unknown": sorted(unknown), "bumps": name in SIZE_MODS, "delta": delta, "syntax": how}
    portable = ("activity-probe.js",) if name == "agents" else ()
    return finish_plan(result, dst, output, dry_run=dry_run, backup=backup, portable=portable)


ACTIVITY_FILES = ("main.js", "model.js", "mod.json", "activity.svg")


def plan_activity(home: Path, *, dry_run: bool, backup: bool) -> tuple[dict, Path, Tree, Tree | None]:
    dst = home / "mods" / "activity-green"
    output = {Path(name): (0o644, embedded_resource(f"mods/activity-green/{name}")) for name in ACTIVITY_FILES}
    try:
        manifest = json.loads(output[Path("mod.json")][1])
        if not isinstance(manifest, dict) or manifest.get("place") != "none":
            raise ValueError("expected a layout-only Activity panel")
    except ValueError as exc:
        raise Refused(f"Activity mod.json is invalid: {exc}") from exc
    for name in ("main.js", "model.js"):
        ok, how = syntax_ok(output[Path(name)][1].decode("utf-8"))
        if not ok:
            raise Refused(f"Activity {name} does not parse ({how})")
    result = {"mod": "activity", "clone": dst.name, "rules": [], "sizes": 0,
              "unknown": [], "bumps": False, "delta": 0, "syntax": how}
    return finish_plan(result, dst, output, dry_run=dry_run, backup=backup, portable=ACTIVITY_FILES)


def finish_plan(result: dict, dst: Path, output: Tree, *, dry_run: bool, backup: bool,
                portable: tuple[str, ...] = ()) -> tuple[dict, Path, Tree, Tree | None]:
    previous = None
    if dst.exists() or dst.is_symlink():
        installed = tree_entries(dst)
        extra = sorted(set(installed) - set(output) - HERDR_GENERATED)
        if extra:
            raise Refused(f"the existing clone has files this run would drop ({', '.join(map(str, extra))}). "
                          "Update the script, or remove those files on purpose.")
        previous = read_tree(dst, without_generated(installed))
        # A rewrite keeps the clone's own Herdr-generated files byte for byte.
        for path in sorted(set(installed) & HERDR_GENERATED):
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


def prune_backups(backups: Path, clone: str, latest: Path) -> None:
    pattern = re.compile(re.escape(clone) + r"\.bak-[0-9]{8}-[0-9]{6}(?:-[0-9]{8})?")
    siblings = [p for p in backups.iterdir() if p != latest and pattern.fullmatch(p.name)
                and not p.is_symlink() and p.is_dir()]
    # A renamed clone retains its old mtime. Use the backup timestamp and ordinal.
    for stale in sorted(siblings, key=lambda p: p.name)[:-2]:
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


def check_layout(home: Path) -> list[str]:
    """The clones only reach the screen through the layout that names them."""
    layout = home / "layouts" / "my-green.json"
    if not layout.is_file():
        return ["  note: layouts/my-green.json not found; the clones are only used by that layout"]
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


def layout_uses_activity(home: Path) -> bool:
    layout = home / "layouts" / "my-green.json"
    try:
        data = json.loads(read_raw(layout))
    except (OSError, ValueError):
        return False  # check_layout reports missing or invalid layouts separately.

    def walk(node):
        if not isinstance(node, dict):
            return False
        content = node.get("content")
        if isinstance(content, dict) and content.get("mod") == "activity-green":
            return True
        children = node.get("children")
        return isinstance(children, list) and any(walk(child) for child in children)

    return walk(data)


def installed_files(directory: Path, names: tuple[str, ...]) -> bool:
    return directory.is_dir() and not directory.is_symlink() and all(
        (directory / name).is_file() and not (directory / name).is_symlink() for name in names
    )


def matches_runtime_package(directory: Path, names: tuple[str, ...]) -> bool:
    if not installed_files(directory, names):
        return False
    # A checkout can convert LF to CRLF on Windows. Other changes require an
    # explicit refresh of the dependency instead of guessing its JS contract.
    for name in names:
        installed = (directory / name).read_bytes().replace(b"\r\n", b"\n")
        expected = embedded_resource(f"mods/{directory.name}/{name}")
        if installed != expected:
            return False
    return True


def preflight_dependencies(home: Path, names: list[str], activity_visible: bool) -> None:
    mods = home / "mods"
    if activity_visible and "tabs" in names and "activity" not in names:
        if not matches_runtime_package(mods / "activity-green", ACTIVITY_FILES):
            raise Refused("Tabs requires Activity from this checkout; also select --only activity")
    if "activity" in names and "agents" not in names:
        agents = mods / "agents-green"
        helper = ("activity-probe.js",)
        if installed_files(agents, ("main.js",)) and matches_runtime_package(agents, helper):
            main = read_raw(agents / "main.js")
            if 'from "./activity-probe.js"' in main and 'publishActivity(' in main and syntax_ok(main)[0]:
                return
        raise Refused("Activity requires Agents with the activity reader from this checkout; also select --only agents")


def main() -> int:
    home_default = os.environ.get("HERDR_APP_HOME") or str(Path.home() / ".config" / "herdr-app")
    parser = argparse.ArgumentParser(description="Re-clone and re-patch the Herdr sidebar mods.")
    parser.add_argument("--home", default=home_default, help=f"Herdr app home (default: {home_default})")
    parser.add_argument("--dry-run", action="store_true", help="report what would change, write nothing")
    parser.add_argument("--no-backup", action="store_true", help="do not keep the previous clone")
    parser.add_argument("--no-color", action="store_true", help="plain text (also honours NO_COLOR and pipes)")
    parser.add_argument("--only", action="append", choices=sorted(set(RULES) | {"activity"}), help="refresh just this mod or package Activity (repeatable)")
    args = parser.parse_args()

    global COLOR
    COLOR = not args.no_color and not os.environ.get("NO_COLOR") and sys.stdout.isatty()

    home = Path(args.home).expanduser()
    if (home / "mods").is_symlink() or not (home / "mods").is_dir():
        print(f"{red('error')} {home / 'mods'} not found. Pass --home with the Herdr app home.", file=sys.stderr)
        return 2

    total = sum(len(v) for v in RULES.values())
    print(f"{bold('herdr mod refresh')} {dim('v' + VERSION)}")
    print(field("home", str(home)))
    print(field("script", f"{total} rules \u00b7 {', '.join(sorted(RULES))}"))
    if args.dry_run:
        print(field("mode", yellow("dry run \u2014 nothing will be written")))
    print()

    activity_visible = layout_uses_activity(home)
    names = list(dict.fromkeys(args.only or [*RULES, *(["activity"] if activity_visible else [])]))
    plans: list = []
    failures: list[tuple[str, str]] = []
    try:
        preflight_dependencies(home, names, activity_visible)
    except (Refused, OSError) as exc:
        failures.append(("dependencies", str(exc)))
    if not failures:
        for name in names:
            try:
                options = dict(dry_run=args.dry_run, backup=not args.no_backup)
                plans.append(plan_activity(home, **options) if name == "activity" else plan_clone(home, name, **options))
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
    results = [plan[0] for plan in plans if not failures or plan[0]["kind"] == "same"]

    for r in results:
        show_mod(r)
    for name, message in failures:
        show_failure(name, message)

    for note in check_layout(home):
        print(f"  {dim('check')} {note.strip().removeprefix('layout ')}")
    print()

    kinds = [r["kind"] for r in results]

    def who(*ks: str) -> str:
        return ", ".join(r["mod"] for r, k in zip(results, kinds) if k in ks) or "-"

    refreshed = "would refresh" if args.dry_run else "refreshed"
    print(f"  {bold('summary')}")
    print(f"    {green(refreshed.ljust(15))} {str(kinds.count('refresh')).ljust(2)} {dim(who('refresh'))}")
    print(f"    {dim('already matches'.ljust(15))} {str(kinds.count('same')).ljust(2)} {dim(who('same'))}")
    print(f"    {(cyan if kinds.count('new') else dim)('new'.ljust(15))} {str(kinds.count('new')).ljust(2)} {dim(who('new'))}")
    print(f"    {(red if failures else dim)('refused'.ljust(15))} {str(len(failures)).ljust(2)} {dim(', '.join(n for n, _ in failures) or '-')}")
    print()
    print(f"  {dim('next')} herdr-app check <home>/mods/<name>{CLONE_SUFFIX} {dim(chr(183))} Herdr hot-reloads mods, no restart")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
