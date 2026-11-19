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
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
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
VERSION = "1.9"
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


def read_tree(root: Path, entries: dict[Path, int | None]) -> Tree:
    return {path: None if mode is None else (mode, (root / path).read_bytes())
            for path, mode in entries.items()}


PROJECT_ROOT = Path(__file__).resolve().parent
REFERENCE_MODS = PROJECT_ROOT / "tests" / "fixtures" / "herdr-v0.1.16"
CANONICAL_MODS = {"agents", "tabs"}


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

    reference, _, _, _ = patch_base(read_raw(REFERENCE_MODS / f"{name}.js"), name)
    canonical = read_raw(PROJECT_ROOT / "mods" / f"{name}-green" / "main.js")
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
    source = tree_entries(src)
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
        output[helper] = (0o644, (PROJECT_ROOT / "mods" / "agents-green" / helper).read_bytes())
    result = {"mod": name, "clone": dst.name, "rules": report, "sizes": sum(sizes.values()),
              "unknown": sorted(unknown), "bumps": name in SIZE_MODS, "delta": delta, "syntax": how}
    return finish_plan(result, dst, output, dry_run=dry_run, backup=backup)


ACTIVITY_FILES = ("main.js", "model.js", "mod.json", "activity.svg")


def plan_activity(home: Path, *, dry_run: bool, backup: bool) -> tuple[dict, Path, Tree, Tree | None]:
    source = PROJECT_ROOT / "mods" / "activity-green"
    dst = home / "mods" / "activity-green"
    output = {Path(name): (0o644, (source / name).read_bytes()) for name in ACTIVITY_FILES}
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
    return finish_plan(result, dst, output, dry_run=dry_run, backup=backup)


def finish_plan(result: dict, dst: Path, output: Tree, *, dry_run: bool, backup: bool) -> tuple[dict, Path, Tree, Tree | None]:
    previous = None
    if dst.exists() or dst.is_symlink():
        installed = tree_entries(dst)
        extra = sorted(set(installed) - set(output))
        if extra:
            raise Refused(f"the existing clone has files this run would drop ({', '.join(map(str, extra))}). "
                          "Update the script, or remove those files on purpose.")
        previous = read_tree(dst, installed)

    kind = "new" if previous is None else "same" if previous == output else "refresh"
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
            target.chmod(mode)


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
            current = read_tree(dst, tree_entries(dst)) if dst.exists() or dst.is_symlink() else None
            if current != previous:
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


def matches_runtime_package(directory: Path, reference: Path, names: tuple[str, ...]) -> bool:
    if not installed_files(directory, names):
        return False
    # A checkout can convert LF to CRLF on Windows. Other changes require an
    # explicit refresh of the dependency instead of guessing its JS contract.
    for name in names:
        installed = (directory / name).read_bytes().replace(b"\r\n", b"\n")
        expected = (reference / name).read_bytes().replace(b"\r\n", b"\n")
        if installed != expected:
            return False
    return True


def preflight_dependencies(home: Path, names: list[str], activity_visible: bool) -> None:
    mods = home / "mods"
    references = PROJECT_ROOT / "mods"
    if activity_visible and "tabs" in names and "activity" not in names:
        if not matches_runtime_package(mods / "activity-green", references / "activity-green", ACTIVITY_FILES):
            raise Refused("Tabs requires Activity from this checkout; also select --only activity")
    if "activity" in names and "agents" not in names:
        agents = mods / "agents-green"
        helper = ("activity-probe.js",)
        if installed_files(agents, ("main.js",)) and matches_runtime_package(agents, references / agents.name, helper):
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
