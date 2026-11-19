// Agents in grouped or priority views; parents take their most urgent sub-agent's place.

import { View, div, image, svg } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
import { agents, terminals, panes, focused, spaces, run, exec, theme, shared, setShared, setAgentOrder, openOverlay, closeOverlay, props, window, layout } from "herdr";
import { ACTIVITY_KEY, autoTargets, publishActivity, refreshActivity, syncActivityTarget } from "./activity-probe.js";

function find(node, id) {
  if (node?.id === id) return node;
  for (const child of node?.children ?? []) {
    const found = find(child, id);
    if (found) return found;
  }
  return null;
}

// The sidebar's rail goes by its width, not a flag: dragging its edge narrows it too.
const narrow = () => (find(layout(), "sidebar")?.size?.px ?? Infinity) < 160;

// To the rail (on macOS wide enough for the traffic lights), or back to the width it had.
function toggleSidebar() {
  const width = find(layout(), "sidebar")?.size?.px;
  if (!narrow()) setShared("sidebar.width", width);
  // Mods edited before the rail went by width still read the flag.
  setShared("sidebar.collapsed", !narrow());
  run("layout.resize", { id: "sidebar", px: narrow() ? (shared("sidebar.width") ?? 268) : window()?.platform === "macos" ? 76 : 44 });
}

const clean = (s) => (s ?? "").replace(/^[^\p{L}\p{N}]+/u, "").trim();

function leadPanes(all) {
  const leads = new Map();
  for (const p of all) {
    if (!p.terminal) continue;
    const current = leads.get(p.tab);
    // First agent, else first focused terminal, else first terminal in the tab.
    if (!current || (!current.program?.agent && (p.program?.agent || (!current.focused && p.focused)))) leads.set(p.tab, p);
  }
  return leads;
}

function title(tab, l) {
  const prog = l?.program?.name;
  const live = clean(l?.title);
  // clean() would strip a path's leading ~ or /: test the title with only its status glyph gone.
  const path = /^[~/]|^[A-Za-z]:\\/.test((l?.title ?? "").replace(/^[^\p{L}\p{N}~/]+/u, ""));
  const telling = live && live !== prog && !path && !live.includes("@") && live.toLowerCase() !== l?.program?.key;
  return (tab.name === prog || !tab.named) && telling ? live : tab.name;
}
const RANK = { blocked: 4, done: 3, working: 2, idle: 1 };
// A sub-agent without a pane isn't in agents(): its raw word, error counting as
// blocked. It's never done: it reports to its parent, and the parent's done is the news.
const kidStatus = (k, listed) => {
  const s = listed.get(k.address) ?? k.status;
  return s === "error" ? "blocked" : s === "done" ? "idle" : s;
};
const SORTS = [
  { id: "priority", label: "Priority", icon: "clock" },
  { id: "grouped", label: "Grouped by space", icon: "layers" },
  { id: "zones", label: "Zones", icon: "panel-left" },
];
const sortOf = () => SORTS.find((s) => s.id === shared("agents.sort")) ?? SORTS[0];
const SECTION = { 4: "Needs you", 3: "Done", 2: "Working", 1: "Idle" };
const SECTION_STATUS = { 4: "blocked", 3: "done", 2: "working" };

// Seconds only where the 1 s tick keeps them honest: working and blocked cards.
function duration(ms, fine = false) {
  const s = Math.floor(ms / 1000);
  const m = Math.floor(s / 60);
  const two = (n) => String(n).padStart(2, "0");
  if (m < 60) {
    if (!fine && m >= 1) return `${m}m`;
    return `${two(m)}:${two(s % 60)}`;
  }
  const h = Math.floor(m / 60);
  if (h < 24) return fine ? `${two(h)}:${two(m % 60)}:${two(s % 60)}` : `${h}h`;
  return `${Math.floor(h / 24)}d`;
}

// The agent's icon from the app's program table: a one-color glyph or a picture.
function icon(p, size, color) {
  if (!p?.icon) return null;
  return p.tint ? svg(p.icon).size(size).flex_none().text_color(color) : image(p.icon).w(size).h(size).flex_none();
}

// gentle-shell runs pi underneath, so neither the program nor any single field gives it
// away: look at everything the core knows about the terminal (argv is the command line).
const GENTLE = /gentle[- ]?shell/i;
const gentleTerm = (t) => GENTLE.test([t?.title, t?.name, t?.template, t?.program?.name, ...(t?.argv ?? [])].filter(Boolean).join(" "));
const gentleShell = (a, all) => gentleTerm(a) || (all ?? []).some((t) => t.address === a?.address && gentleTerm(t));
// The rose always marks it; the brand color only while it is the focused agent.
function agentIcon(a, size, color, all) {
  if (gentleShell(a, all)) return svg("mods/agents-green/gentle-shell.svg").size(size).flex_none().text_color(a?.focused ? "#FF00E5" : color);
  return icon(a.program, size, color);
}

export default class Agents extends View {
  init(_props, cx) {
    if (props()?.sortMenu) return;
    this.folded = new Set();
    this.expandedSubagents = new Set();
    // Each agent's last state and when it changed (ms), kept across restarts.
    this.changed = JSON.parse(localStorage.getItem("changed") ?? "{}");
    this.pendingPins = JSON.parse(localStorage.getItem("pins") ?? "[]");
    if (!this.pendingPins.length) localStorage.removeItem("pins");
    this.migratingPins = new Set();
    this.activityScan = {};
    if (shared(ACTIVITY_KEY) != null) setShared(ACTIVITY_KEY, null);
    cx.timer.every(2000, (cx) => {
      const cleared = this.syncPublishedActivity(this.activityTarget());
      if (cleared) cx.notify();
      if (this.activityScan.pending) return;
      cx.spawn(async (cx) => {
        const changed = await refreshActivity(this.activityScan, () => this.activityTarget(), exec);
        publishActivity(this.activityScan, this.activityTarget(), shared, setShared);
        if (changed) cx.notify();
      });
    });
    cx.timer.every(30000, (cx) => cx.notify());
    // A working agent's clock has to move: refresh every second while anything is loud.
    cx.timer.every(1000, (cx) => { if (this.loud) cx.notify(); });
  }

  // Stamps agents whose state changed. Done and idle count as one: looking at a
  // finished agent turns done into idle, and looking isn't the agent doing anything.
  track(list, now) {
    let dirty = false;
    for (const a of list) {
      const s = a.status === "done" ? "idle" : a.status;
      const loud = s === "working" || s === "blocked";
      const prev = this.changed[a.address];
      if (prev?.s === s && prev?.loud === loud) continue;
      // A loud agent swapping between working and blocked keeps its clock.
      this.changed[a.address] = { s, loud, at: loud && prev?.loud ? prev.at : now };
      dirty = true;
    }
    if (!dirty) return;
    // Gone and old: the list alone is empty right after a start.
    const listed = new Set(list.map((a) => a.address));
    for (const [k, c] of Object.entries(this.changed)) if (!listed.has(k) && now - c.at > 30 * 86400000) delete this.changed[k];
    localStorage.setItem("changed", JSON.stringify(this.changed));
  }

  // Keep offline pins until their terminal returns, and keep each pending until
  // core echoes the label so a failed write doesn't erase the old pin.
  migratePins(all) {
    const listed = new Map(all.filter((t) => t.state === "live").map((t) => [t.address, t]));
    const pending = this.pendingPins.filter((address) => {
      const terminal = listed.get(address);
      if (!terminal) return true;
      if (terminal.labels?.["herdr.pinned"]) return false;
      if (!this.migratingPins.has(address)) {
        this.migratingPins.add(address);
        run("terminal.pin", { terminal: address, pinned: true });
      }
      return true;
    });
    if (pending.length === this.pendingPins.length) return;
    this.pendingPins = pending;
    if (pending.length) localStorage.setItem("pins", JSON.stringify(pending));
    else localStorage.removeItem("pins");
  }

  since(a) {
    return this.changed[a.address]?.at ?? 0;
  }

  rank(a) {
    return RANK[a.status] ?? 0;
  }

  sortMenu(t) {
    const on = sortOf().id;
    return v_flex()
      .w_full()
      .p(5)
      .bg(t.popover)
      .text_size(14.8)
      .child(div().px(8).pt(4).pb(6).text_size(13).text_color(t.dim).child("Sort agents"))
      .children(SORTS.map((s) => h_flex()
        .id(`sort-${s.id}`)
        .h(31)
        .px(8)
        .gap(9)
        .rounded(7)
        .items_center()
        .text_color(t.foreground)
        .hover((el) => el.bg(t.hover))
        .on_click(() => {
          setShared("agents.sort", s.id);
          closeOverlay(props().overlay);
        })
        .child(svg(`mods/workspace-chrome/${s.icon}.svg`).size(14).flex_none().text_color(t.muted))
        .child(div().flex_1().child(s.label))
        .when(s.id === on, (el) => el.child(svg("mods/workspace-chrome/check.svg").size(14).flex_none().text_color(t.foreground)))));
  }

  peek(addr) {
    run("terminal.peek", { terminal: addr });
  }

  syncPublishedActivity(target) {
    const generation = this.activityScan.generation;
    const cleared = syncActivityTarget(this.activityScan, target);
    if (this.activityScan.generation !== generation) publishActivity(this.activityScan, target, shared, setShared);
    return cleared;
  }

  activityTarget() {
    const root = layout();
    const panel = find(root, "panel");
    const activityVisible = panel && !panel.hidden && find(root, "panel-body")?.active === "activity";
    if (!activityVisible && (narrow() || sortOf().id !== "zones")) return null;
    const on = spaces().find((s) => s.active)?.machine;
    if (!on) return null;
    const all = terminals();
    return autoTargets(on, agents().filter(a => gentleShell(a, all)), all);
  }

  // Live sub-agents of `addr`, depth first, each with the tree lines in front of it.
  tree(all, addr, lead = []) {
    const kids = all.filter((k) => k.parent === addr && k.state === "live");
    return kids.flatMap((k, i) => {
      const last = i === kids.length - 1;
      return [
        { t: k, lines: [...lead, last ? "└" : "├"] },
        ...this.tree(all, k.address, [...lead, last ? "" : "│"]),
      ];
    });
  }

  subRow(t, s, shown, compact) {
    const k = s.t;
    const st = kidStatus(k, this.listed);
    const pic = icon(k.program, 14, t.foreground);
    const on = k.address === shown;
    return h_flex()
      .id(`sub-${k.address}`)
      .pl(39)
      .pr(8)
      .rounded(8)
      .h(26)
      .flex_none()
      .gap(0)
      .items_center()
      .text_size(14.5)
      .when(on, (el) => el.bg(t.raised))
      .hover((s) => s.bg(t.hover))
      .on_click(() => (this.listed.has(k.address) ? run("pane.focus", { terminal: k.address }) : this.peek(k.address)))
      .children(s.lines.map(l => div().self_start().mt(-4).w(9).h(17).mr(4).flex_none()
        .when(Boolean(l), el => el.border_l(1.5).border_color(t.input))
        .when(l === "└" || l === "├", el => el.border_b(1.5).rounded_bl(6))))
      .when(Boolean(pic), el => el.child(div().mr(8).child(pic)))
      .child(div().flex_1().truncate().text_color(on ? t.foreground : t.muted).child(k.name || k.template || k.program?.name || k.address))
      .child(this.status(t, { status: st }, compact));
  }

  // compact: a ! for blocked where a header already says "Needs you".
  status(t, a, compact = false) {
    const color = t[a.status] ?? t.dim;
    if (a.status === "working") return svg("mods/workspace-chrome/spinner.svg").size(12).mx(1).flex_none().text_color(t.working).spin(900);
    if (a.status === "blocked" && compact) return div().size(14).flex_none().rounded(4).bg(t.blocked + "26").text_size(12).font_bold().text_color(t.blocked).flex().items_center().justify_center().child("!");
    if (a.status === "blocked") return div().flex_none().px(6).h(18).rounded(5).bg(t.blocked + "26").text_size(12).font_semibold().text_color(t.blocked).flex().items_center().child("Needs you");
    // Idle: a ring; done: a dot.
    if (a.status === "idle") return div().size(7).mx(3).flex_none().rounded(4).border(1.5).border_color(t.idle ?? t.dim);
    return div().size(7).mx(3).flex_none().rounded(4).bg(a.status === "done" ? color : t.dim + "00");
  }

  render(cx) {
    const t = theme();
    if (props()?.sortMenu) return this.sortMenu(t);
    const collapsed = narrow();
    const sort = sortOf();
    let list = agents();
    this.listed = new Map(list.map((a) => [a.address, a.status]));
    // The machine only earns a line when agents are not all on the same one.
    const showMachine = new Set(list.map((a) => (a.address.includes("/") ? a.address.split("/")[0] : "local"))).size > 1;
    const all = terminals();
    this.migratePins(all);
    const shown = focused()?.agent;
    const now = Date.now();
    this.loud = list.some((a) => a.status === "working" || a.status === "blocked");
    this.track(list, now);
    // A kept sub-agent (one with a pane) is in agents() too: where a tree shows
    // it, it gets no row of its own, unless it's pinned.
    const nested = new Set(collapsed ? [] : list.flatMap((a) => this.tree(all, a.address).map((s) => s.t.address)));
    const scanTarget = this.activityTarget();
    if (this.activityScan) this.syncPublishedActivity(scanTarget);
    const activityScan = !collapsed && sort.id === "zones" ? this.activityScan : null;
    for (const address of this.expandedSubagents) {
      if ((activityScan?.result?.[address]?.items.length ?? 0) <= 2) this.expandedSubagents.delete(address);
    }
    // A matched nested session owns its own subagent rows, never its Herdr parent's card.
    list = list.filter((a) => {
      const reading = activityScan?.result?.[a.address];
      return a.pinned || !nested.has(a.address) || Boolean(reading?.active || reading?.context?.attention);
    });
    const tabCounts = new Map();
    for (const a of list) tabCounts.set(a.tab, (tabCounts.get(a.tab) ?? 0) + 1);
    const byPriority = sort.id === "priority";
    const urgency = new Map(list.map((a) => [a.address, Math.max(this.rank(a), ...this.tree(all, a.address).map((s) => RANK[kidStatus(s.t, this.listed)] ?? 0))]));
    const rankOf = (a) => urgency.get(a.address);
    if (byPriority) list = [...list].sort((x, y) => rankOf(y) - rankOf(x) || this.since(y) - this.since(x) || y.seq - x.seq);
    const pinned = list.filter((a) => a.pinned);
    const rest = list.filter((a) => !a.pinned);
    list = [...pinned, ...rest];
    // Zones choose exactly one group per session: attention, working/waiting, or quiet.
    const attention = (a) => {
      const kind = activityScan?.result?.[a.address]?.context?.attention;
      return kind === "question" ? "Question pending" : kind === "approval" ? "Approval pending" : null;
    };
    const waiting = (a) => (a.status === "idle" || a.status === "done") &&
      (activityScan?.result?.[a.address]?.active ?? 0) > 0;
    const zoneBlocked = [], zoneWorking = [], zoneQuiet = [];
    for (const a of list) {
      if (a.status === "blocked" || attention(a)) zoneBlocked.push(a);
      else if (a.status === "working" || waiting(a)) zoneWorking.push(a);
      else zoneQuiet.push(a);
    }
    const zoneList = sort.id === "zones" ? [...zoneBlocked, ...zoneWorking, ...zoneQuiet] : list;
    setAgentOrder(zoneList.map((a) => a.address));

    const withKids = (a, i) => {
      const subs = collapsed ? [] : this.tree(all, a.address);
      const r = row(a, i, subs);
      if (this.folded.has(a.address)) return [r];
      return [r, ...subs.map((s) => this.subRow(t, s, shown, byPriority))];
    };

    // The fold chevron; folded, the count too, colored by the most urgent one.
    const fold = (a, subs) => {
      const sts = subs.map((s) => kidStatus(s.t, this.listed));
      const top = sts.reduce((m, s) => ((RANK[s] ?? 0) > (RANK[m] ?? 0) ? s : m), null);
      const open = !this.folded.has(a.address);
      return div()
        .id(`fold-${a.address}`)
        .h(18)
        .px(3)
        .gap(3)
        .flex()
        .items_center()
        .rounded(4)
        .text_size(13)
        .text_color(open ? t.dim : (t[top] ?? t.dim))
        .cursor_pointer()
        .hover((s) => s.bg(t.hover).text_color(t.foreground))
        .on_click((_e, cx) => {
          cx.stop_propagation();
          open ? this.folded.add(a.address) : this.folded.delete(a.address);
          cx.notify();
        })
        .child(svg(`mods/workspace-chrome/chevron-${open ? "down" : "right"}.svg`).size(11).flex_none())
        .when(!open, (el) => el.child(String(subs.length)));
    };

    // A row reads "space \u00b7 detail": the detail is a tab someone named or the
    // agent's own title, never an automatic tab number unless two rows would
    // otherwise read the same.
    // Read the pane snapshot once: every host read copies the whole list into JS.
    const leads = leadPanes(panes());
    const tabs = new Map(spaces().flatMap(s => s.tabs).map(tab => [tab.id, tab]));
    const labels = new Map(list.map(a => {
      const tab = tabs.get(a.tab);
      const many = tabCounts.get(a.tab) > 1;
      return [a.address, tab ? title(many ? { ...tab, named: false } : tab, many ? a : leads.get(a.tab)) : (a.title || a.program?.name || "")];
    }));
    const label = (a) => labels.get(a.address);
    const detail = new Map(list.map(a => [a.address, /^\d+$/.test(label(a)) ? null : label(a)]));
    const seen = {};
    for (const a of list) { const k = `${a.space_name}\u0000${detail.get(a.address) ?? ""}`; seen[k] = (seen[k] ?? 0) + 1; }
    for (const a of list) {
      if (detail.get(a.address) == null && seen[`${a.space_name}\u0000`] > 1) detail.set(a.address, label(a));
    }

    const row = (a, i, subs = []) => {
      const pic = agentIcon(a, 16, a.focused ? t.foreground : t.muted, all);
      const more = detail.get(a.address);
      // An agent on another machine (`vps/t7`) says which.
      const machine = a.address.includes("/") ? a.address.split("/")[0] : null;
      if (collapsed) {
        return h_flex()
          .id(`ag-${a.address}`)
          .h(26)
          .px(8)
          .flex_none()
          .items_center()
          .gap(4)
          .hover((s) => s.bg(t.hover))
          .on_click(() => run("pane.focus", { pane: a.pane }))
          .child(div().flex_1().min_w(0).whitespace_nowrap().text_right().text_color(t.muted).child(String(i + 1)))
          .child(h_flex().w(14).flex_none().items_center().justify_center().child(this.status(t, a, true)));
      }
      const when = this.since(a);
      const idle = a.status === "idle" && !a.focused;
      const isPinned = a.pinned;
      const pin = div()
        .id(`pin-${a.address}`)
        .flex_none()
        .p(2)
        .rounded(4)
        .text_color(t.dim)
        .cursor_pointer()
        .hover((s) => s.bg(t.hover).text_color(t.foreground))
        .tooltip(isPinned ? "Unpin" : "Pin to the top")
        .on_click((_e, cx) => {
          cx.stop_propagation();
          run("terminal.pin", { terminal: a.address, pinned: !isPinned });
          // The row moves away from under the pointer, and no hover-out comes.
          this.hovered = null;
          cx.notify();
        })
        .child(svg(`mods/workspace-chrome/${isPinned ? "pin-off" : "pin"}.svg`).size(13));
      // Under a space header the space goes without saying; an automatic tab number says nothing.
      // Without a space header above (priority, pinned) the row names its space.
      const full = byPriority || isPinned;
      const name = full ? a.space_name || label(a) : more ?? (/^\d+$/.test(label(a)) ? a.program?.name || label(a) : label(a));
      return h_flex()
        .id(`ag-${a.address}`)
        .px(8)
        .h(30)
        .flex_none()
        .rounded(8)
        .items_center()
        .gap(9)
        .when(a.focused, (el) => el.bg(t.raised))
        .cursor_pointer()
        .hover((s) => s.bg(t.hover))
        .on_hover((on, cx) => {
          if (on) this.hovered = a.address;
          else if (this.hovered === a.address) this.hovered = null;
          cx.notify();
        })
        .on_click(() => run("pane.focus", { pane: a.pane }))
        .when(Boolean(pic), el => el.child(div().id(`agent-fold-${a.address}`)
          .when(subs.length > 0, el => el.on_click((_e, cx) => {
            cx.stop_propagation();
            this.folded.has(a.address) ? this.folded.delete(a.address) : this.folded.add(a.address);
            cx.notify();
          })).child(pic)))
        .child(h_flex().flex_1().min_w(0).gap(5).items_center()
          .child(div().min_w(0).max_w(full && more ? 120 : 200).truncate().text_color(idle ? t.muted : t.foreground).child(name))
          .when(full && Boolean(more), el => el.child(div().flex_1().min_w(0).truncate().text_color(t.dim).child(`\u00b7 ${more}`))))
        .when(Boolean(machine), el => el.child(div().text_size(11.5).text_color(t.dim).child(machine)))
        .when(subs.length > 0, el => el.child(fold(a, subs)))
        .when(this.hovered === a.address, el => el.child(pin))
        .when(this.hovered !== a.address && Boolean(when), el => el.child(div().flex_none().text_size(13).text_color(t.dim).child(duration(now - when))))
        .child(this.status(t, a, byPriority && !isPinned));
    };

    // Groups in list order: spaces (grouped) or priority sections. Agents of a
    // space are next to each other in agents(), so neighbours make a group.
    const groups = pinned.length ? [{ id: "pinned", label: "Pinned", status: null, members: pinned }] : [];
    for (const a of rest) {
      const r = rankOf(a) || RANK.idle;
      const id = byPriority ? `sec-${r}` : `sp-${a.space}`;
      if (groups.at(-1)?.id === id) groups.at(-1).members.push(a);
      else groups.push({ id, label: byPriority ? SECTION[r] : a.space_name || "", status: byPriority ? SECTION_STATUS[r] : null, members: [a] });
    }

    // A group's header; it folds the group. Folded, it says how many and the most urgent state.
    const header = (g) => {
      const open = !this.folded.has(g.id);
      const top = g.members.reduce((m, a) => ((RANK[a.status] ?? 0) > (RANK[m] ?? 0) ? a.status : m), null);
      return h_flex()
        .id(g.id)
        .px(8)
        .pt(8)
        .h(30)
        .flex_none()
        .gap(6)
        .items_center()
        .text_size(13)
        .font_medium()
        .cursor_pointer()
        .hover((s) => s.text_color(t.foreground))
        .on_click((_e, cx) => {
          open ? this.folded.add(g.id) : this.folded.delete(g.id);
          cx.notify();
        })
        .child(div().truncate().text_color(t[g.status] ?? t.dim).child(g.label))
        .when(byPriority || !open, (el) => el.child(div().text_color(t.dim).child(String(g.members.length))))
        .child(div().flex_1())
        .when(!open, (el) => el
          .when(!byPriority && top && top !== "idle", (el) => el.child(this.status(t, { status: top }, true)))
          .child(svg("mods/workspace-chrome/chevron-right.svg").size(11).flex_none().text_color(t.dim)));
    };
    // Zones: a card per agent, its time the largest thing in it. Only what needs you and
    // what works gets a zone; the rest folds into one row until you open it.
    const activity = (a) => {
      const tab = tabs.get(a.tab);
      const host = showMachine ? (a.address.includes("/") ? a.address.split("/")[0] : "local") : null;
      const about = leads.get(a.tab)?.branch ?? (tab?.named ? tab.name : null);
      const what = [host, about].filter(Boolean).join(" \u00b7 ");
      return what || null;
    };
    const zoneTag = (text, color, count) => h_flex()
      .w_full().px(14).pt(12).pb(4).flex_none().gap(6).items_center()
      .child(div().text_size(13).font_semibold().text_color(color).child(text.toUpperCase()))
      .child(div().text_size(13).text_color(t.dim).child(String(count)));
    const card = (a) => {
      const attentionLabel = attention(a);
      const st = attentionLabel ? "blocked" : a.status ?? "idle";
      const waitingOnSubagents = !attentionLabel && waiting(a);
      const color = (waitingOnSubagents ? t.working : t[st]) ?? t.dim;
      const loud = st === "working" || st === "blocked";
      const pic = agentIcon(a, 15, a.focused ? t.foreground : t.muted, all);
      const what = activity(a);
      const reading = activityScan?.result?.[a.address];
      const items = reading?.items ?? [];
      const expanded = this.expandedSubagents.has(a.address);
      const hidden = Math.max(0, items.length - 2);
      const unlisted = Math.max(0, (reading?.active ?? 0) - items.length);
      const stateLabel = attentionLabel ?? (reading?.active
        ? (waitingOnSubagents ? `Waiting on ${reading.active} ${reading.active === 1 ? "subagent" : "subagents"}` : `Active: ${reading.active}`)
        : null);
      const branch = () => h_flex().gap(4).min_w(0).items_center()
        .child(div().w(6).h(1).flex_none().bg(t.border));
      const childRow = ({ name, state, step }) => branch().h(19)
        .child(div().flex_1().min_w(0).truncate().text_size(11).text_color(t.foreground).tooltip(name || "Subagent").child(name || "Subagent"))
        .child(div().flex_none().text_size(11).text_color(state === "running" ? t.working : t.muted).child(state))
        .when(Boolean(step && step !== state), (el) => el.child(div().max_w(54).min_w(0).truncate()
          .text_size(11).text_color(t.muted).tooltip(step).child(`· ${step}`)));
      return v_flex()
        .id(`zone-${a.address}`)
        .mx(10).mb(4).px(8).py(5)
        .rounded(2)
        .border_l(2).border_color(color)
        .bg(color + (a.focused ? "1A" : "0D"))
        .cursor_pointer()
        .hover((s) => s.bg(t.hover))
        .on_click(() => run("pane.focus", { pane: a.pane }))
        .child(h_flex().gap(5).items_center()
          .when(Boolean(pic), (el) => el.child(div().flex_none().child(pic)))
          .child(div().flex_1().min_w(0).truncate().text_size(12).font_semibold().text_color(t.foreground).child(a.space_name || label(a)))
          .when(st === "working", (el) => el.child(svg("mods/workspace-chrome/spinner.svg").size(11).flex_none().text_color(t.working).spin(900)))
          .child(div().flex_none().text_size(11).font_medium().text_color(loud ? color : t.muted).child(duration(now - this.since(a), loud))))
        .when(Boolean(stateLabel || what), (el) => el.child(h_flex().pl(20).min_w(0).gap(5).items_center()
          .when(Boolean(stateLabel), (row) => row.child(div().flex_none().text_size(11)
            .text_color(attentionLabel || waitingOnSubagents ? color : t.muted).child(stateLabel)))
          .when(Boolean(what), (row) => row.child(div().flex_1().min_w(0).truncate().text_size(11).text_color(t.muted).tooltip(what).child(what)))))
        .when(items.length > 0 || unlisted > 0, (el) => el.child(v_flex().ml(8).mt(2).min_w(0).border_l(1).border_color(t.border)
          .children(items.slice(0, 2).map(childRow))
          .when(hidden > 0, (tree) => tree.child(branch().id(`zone-subagents-toggle-${a.address}`).h(24).cursor_pointer()
            .hover((s) => s.bg(t.hover))
            .on_click((_event, cx) => {
              cx.stop_propagation();
              if (expanded) this.expandedSubagents.delete(a.address);
              else this.expandedSubagents.add(a.address);
              cx.notify();
            })
            .child(div().text_size(11).text_color(t.working).child(expanded ? "Show fewer" : `+${hidden} ${hidden === 1 ? "subagent" : "subagents"}`))
            .child(svg(`mods/workspace-chrome/chevron-${expanded ? "down" : "right"}.svg`).size(10).flex_none().text_color(t.working))))
          .when(expanded, (tree) => tree.children(items.slice(2).map(childRow)))
          .when(unlisted > 0 && (expanded || hidden === 0), (tree) => tree.child(branch().h(19)
            .child(div().text_size(11).text_color(t.muted).child(`+${unlisted} more`))))));
    };
    const zoneRows = () => {
      const rows = [];
      if (zoneBlocked.length) rows.push(zoneTag("Needs you", t.blocked, zoneBlocked.length), ...zoneBlocked.map(card));
      if (zoneWorking.length) rows.push(zoneTag("Now", t.working, zoneWorking.length), ...zoneWorking.map(card));
      if (zoneQuiet.length) {
        const open = !this.folded.has("zone-quiet");
        rows.push(h_flex()
          .id("zone-quiet-row").w_full().px(14).pt(12).pb(4).flex_none().gap(6).items_center()
          .cursor_pointer()
          .hover((s) => s.bg(t.hover))
          .on_click((_e, cx) => { open ? this.folded.add("zone-quiet") : this.folded.delete("zone-quiet"); cx.notify(); })
          .child(div().text_size(13).font_semibold().text_color(t.dim).child("IDLE"))
          .child(div().text_size(13).text_color(t.dim).child(String(zoneQuiet.length)))
          .child(div().flex_1())
          .child(svg(`mods/workspace-chrome/chevron-${open ? "down" : "right"}.svg`).size(11).flex_none().text_color(t.dim)));
        if (open) rows.push(...zoneQuiet.map(card));
      }
      return rows;
    };
    const rows = collapsed
      ? list.flatMap(withKids)
      : sort.id === "zones"
        ? zoneRows()
        : groups.flatMap((g) => [header(g), ...(this.folded.has(g.id) ? [] : g.members.flatMap(withKids))]);

    return v_flex()
      .size_full()
      .min_h(0)
      .bg(t.surface)
      .border_t(1)
      .border_color(t.border)
      .text_size(15)
      .when(!collapsed, (el) =>
        el.child(
          h_flex()
            .px(16)
            .h(41)
            .pt(14)
            .pb(5)
            .flex_none()
            .items_center()
            .justify_between()
            .child(div().text_size(13.5).font_medium().text_color(t.dim).child("Agents"))
            .when(Boolean(activityScan?.message), (el) => el.child(div().text_size(11).text_color(t.dim).child(activityScan.message)))
            .child(
              div()
                .id("ag-sort")
                .text_size(13)
                .text_color(t.dim)
                .hover((s) => s.text_color(t.foreground))
                .on_click(() => openOverlay({ mod: "agents-green", kind: "popup", width: 200, height: 140, props: { sortMenu: true } }))
                .tooltip(`Sort agents: ${sort.label}`)
                .child(svg(`mods/workspace-chrome/${sort.icon}.svg`).size(14)),
            ),
        ),
      )
      .when(list.length === 0 && !collapsed, (el) =>
        el.child(div().px(12).text_size(14).text_color(t.dim).child("No agent status yet. Agents show up here when they report their status. Older versions and agents inside tmux may not.")),
      )
      .child(v_flex().id("ag-list").flex_1().min_h(0).px(collapsed ? 0 : 8).overflow_y_scrollbar().mode("always").children(rows))
      .when(collapsed, (el) =>
        el.child(
          h_flex()
            .h(28)
            .items_center()
            .justify_center()
            .child(
              div()
                .id("collapse")
                .text_size(15)
                .text_color(t.dim)
                .hover((s) => s.text_color(t.foreground))
                .on_click(toggleSidebar)
                .child("»"),
            ),
        ),
      );
  }
}
