import { View, div, image, svg } from "gpui-kit";
import { h_flex, v_flex, Progress, ProgressTrack, ProgressIndicator, Tabs, Tab } from "gpui-base";
import { theme, run, props, window, shared, setShared, updates, layout, home, readTextFile, exec, machines } from "herdr";
import { CREDITS_KEY, CREDITS_OTHER, CREDITS_ACTIVE, CREDITS_ROUTE, CREDITS_TICK, CREDITS_RETRY, creditsWait, due, footerCopy, localProviders, fetchProviders, remoteCredits, creditColor, creditPercent, creditPercentText, readingTitle, readingTooltip, panelNum, activeId, sameCredits, sameReading, creditsUrl, openUrlArgv } from "./providers.js";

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

export default class WorkspaceChrome extends View {
  init(p, cx) {
    // The last readings survive a redraw; the timer is the only thing that pays for new ones.
    this.nanReadings = shared(CREDITS_KEY) ?? null;
    this.otherReadings = shared(CREDITS_OTHER) ?? {};
    this.activeTab = shared(CREDITS_ACTIVE) ?? null;
    // The brand and the footer are this mod mounted twice and share one module: only the
    // footer draws the meters, so only it polls and resizes its block. The brand asked
    // first in layout order and spent due()'s interval, so the footer kept the empty
    // cache it read here until a layout change remounted it.
    let live = p;
    try { live = props() ?? p; } catch { live = p; }
    if (!footerCopy(live, p)) return;
    this.fitFooter(this.allReadings(), activeId(this.allReadings(), this.activeTab));
    // The timer ticks every few seconds and `due` decides which of those ticks asks: a
    // minute once a reading is on screen, seconds while the first one is still missing.
    this.tries = 0;
    this.refreshCredits(cx);
    cx.timer.every(CREDITS_RETRY, cx => this.refreshCredits(cx));
  }

  // The readings come from each provider's usage endpoint, with the credentials the
  // session already pays with (Pi's own, read from its agent folder). Any failure keeps
  // the last reading and, before the first one, leaves the block out: the footer never
  // shows a guess. Only GETs go out — a spent session hides its provider, it never
  // rotates Pi's refresh token.
  async refreshCredits(cx) {
    if (this.creditsBusy) return;
    // The brand and the footer are two copies of this mod sharing the module: one
    // question per interval, whichever copy asks first.
    if (!due(Date.now(), creditsWait(Object.keys(this.allReadings()).length > 0, this.tries))) return;
    this.tries += 1;
    this.creditsBusy = true;
    try {
      const providers = await localProviders(async path => readTextFile(path), home());
      let next = await fetchProviders(fetch, providers);
      // The credentials can live where the session runs, not where the window runs (a
      // Herdr machine over SSH): the probe asks there and only the raw answers come back.
      if (!Object.keys(next).length) {
        const route = shared(CREDITS_ROUTE) ?? {};
        const found = await remoteCredits(exec, machines().map(m => m.name), route);
        if (found) {
          next = found.readings;
          if (found.machine !== route.machine || found.python !== route.python) {
            setShared(CREDITS_ROUTE, { machine: found.machine, python: found.python });
          }
        }
      }
      const nan = next.nan ?? null;
      const others = {};
      for (const id of ["codex", "claude"]) if (next[id]) others[id] = next[id];
      const all = nan ? { nan, ...others } : { ...others };
      this.fitFooter(all, activeId(all, this.activeTab));
      const changed = (nan ? !sameCredits(this.nanReadings, nan) : Boolean(this.nanReadings))
        || ["codex", "claude"].some(id => !sameReading(this.otherReadings[id], others[id]));
      if (!changed) return;
      this.nanReadings = nan;
      this.otherReadings = others;
      setShared(CREDITS_KEY, nan);
      setShared(CREDITS_OTHER, others);
      cx.notify();
    } catch {
      // A failed refresh keeps the readings on screen.
    } finally {
      this.creditsBusy = false;
    }
  }

  // The tab strip (design/provider-meters, artboard 03 "Pestañas con medidores"): one
  // tab per logged-in provider with a reading, the active one raised. gpui-base's
  // Tabs/Tab carry the tablist/tab roles and the selected state (a plain role("tab") is
  // not in gpui-kit's Role union); the strip hides while there is no reading, as the
  // credits row always did. Only providers with a reading get a tab (S5).
  creditTabs(t) {
    const readings = this.allReadings();
    const ids = ["nan", "codex", "claude"].filter(id => Boolean(readings[id]));
    if (!ids.length) return null;
    const on = activeId(readings, this.activeTab);
    const marks = { nan: "mods/workspace-chrome-green/nan.png", codex: "mods/workspace-chrome-green/openai.svg", claude: "mods/workspace-chrome-green/anthropic.svg" };
    const names = { nan: "NaN", codex: "Codex", claude: "Claude" };
    return Tabs.new("provider-tabs").accessibility_label("Pi providers").h_flex().w_full().gap(4).px(8).pt(6).items_center()
      .children(ids.map(id => {
        const here = id === on;
        const mark = id === "nan"
          ? image(marks[id]).size(14).flex_none().rounded(2)
          : svg(marks[id]).size(14).flex_none().text_color(here ? t.foreground : t.dim);
        return Tab.new(`provider-tab-${id}`).selected(here).flex_1().h(24).gap(5).items_center().justify_center()
          .rounded(6).text_size(11.5).cursor_pointer()
          .on_click((_e, cx) => { this.activeTab = id; setShared(CREDITS_ACTIVE, id); this.fitFooter(readings, id); cx.notify(); })
          .when(here, el => el.bg(t.raised).border(1).border_color(t.border).text_color(t.foreground))
          .when(!here, el => el.text_color(t.dim))
          .child(mark)
          .child(div().child(names[id]));
      }));
  }

  // The active provider's panel: header (title + figures/reset), then one labelled bar
  // per window the provider reports. NaN's single bar comes from used/allowance; the
  // session providers carry their own windows. The panel is the provider's link; no
  // hover background, the block keeps its look.
  creditPanel(t) {
    const readings = this.allReadings();
    const on = activeId(readings, this.activeTab);
    if (!on) return null;
    const r = readings[on];
    const tip = readingTooltip(r);
    const num = panelNum(r);
    const windows = on === "nan"
      ? [{ label: "", pct: creditPercent(r), resets: null }]
      : r.windows ?? [];
    const bars = windows.map(w => {
      const tone = creditColor(w.pct, t);
      const figure = on === "nan" ? creditPercentText(r) : `${Math.round(w.pct)}%`;
      return h_flex().w_full().h(15).items_center().gap(8)
        .when(Boolean(w.label), el => el.child(div().flex_none().w(44).text_size(11.5).text_color(t.dim).child(w.label)))
        .child(Progress.new(`provider-bar-${w.label || on}`).value(w.pct).accessibility_label(tip).flex_1()
          .child(ProgressTrack.new().w_full().h(3).rounded(2).bg(t.border)
            .child(ProgressIndicator.new().h_full().w(`${w.pct}%`).rounded(2).bg(tone))))
        .child(div().flex_none().text_size(11.5).text_color(tone).child(figure));
    });
    const head = h_flex().w_full().h(15).items_center().text_size(11.5)
      .child(div().text_color(t.muted).child(readingTitle(r)))
      .when(Boolean(num), el => el.child(div().flex_1()))
      .when(Boolean(num), el => el.child(div().text_color(t.foreground).child(num)));
    // The panel is as tall as its rows — pt 4 + header 15 + rows of 15 with gap 4 + pb 4
    // — and the footer block follows it (fitFooter), so NaN keeps the artboard's compact
    // height and Claude's three windows still fit. child() takes one argument: the bars
    // go through children().
    const panelPx = 8 + 15 + 19 * Math.max(1, windows.length);
    return v_flex().id("provider-panel").w_full().h(panelPx).justify_center().pt(4).px(8).pb(4).gap(4).cursor_pointer().role("link")
      .on_click(() => this.openCredits(on)).tooltip(tip)
      .children([head, ...bars]);
  }

  // Rows a provider's panel draws: NaN one bar (credits), the session providers their
  // reported windows.
  panelRowCount(id, r) {
    if (!r) return 0;
    return id === "nan" ? 1 : (r.windows?.length ?? 0);
  }

  // The footer block (id `sidebar-footer` in the layout) is a fixed px height: tabs 30
  // (pt 6 + h 24) + panel (8 + 15 + 19 * rows) + divider 11 + Settings 28 + Add machine
  // 28 + footer pt 4 pb 8. The collapsed rail has its own short block (21) and, with no
  // reading, the two menu rows alone take 69 px as before the meters.
  footerHeight(rows) {
    if (!rows) return 69;
    if (narrow()) return 100;
    return 132 + 19 * rows;
  }

  // Resizes the shown layout's footer block when the active provider's row count
  // changes, so the panel never clips and the NaN view stays as compact as the artboard.
  fitFooter(all, on) {
    const px = this.footerHeight(on ? this.panelRowCount(on, all[on]) : 0);
    if (this.footerPx === px) return;
    this.footerPx = px;
    run("layout.resize", { id: "sidebar-footer", px });
  }

  // The NaN reading under its old name (the shared cache and the rail dot keep working)
  // plus the session providers' readings.
  allReadings() {
    const all = {};
    if (this.nanReadings) all.nan = this.nanReadings;
    for (const id of ["codex", "claude"]) if (this.otherReadings?.[id]) all[id] = this.otherReadings[id];
    return all;
  }

  // On the collapsed rail the block is the 32 px bar plus a dot of the active
  // provider's colour (S7), opening that provider's page.
  creditRow(t) {
    const readings = this.allReadings();
    const on = activeId(readings, this.activeTab);
    if (!on) return null;
    const r = readings[on];
    const spent = r.kind === "nan" && (r.frozen || r.remaining <= 0);
    const pct = on === "nan"
      ? creditPercent(r)
      : Math.min(100, Math.max(0, r.windows?.[0]?.pct ?? 0));
    const tone = creditColor(spent ? 100 : pct, t);
    const tip = readingTooltip(r);
    return v_flex().id("nan-credits").w_full().items_center().pt(4).gap(6).cursor_pointer().role("link")
      .on_click(() => this.openCredits(on)).tooltip(tip)
      .child(Progress.new("nan-credits-bar").value(pct).accessibility_label(tip).w(32)
        .child(ProgressTrack.new().w(32).h(3).rounded(2).bg(t.border)
          .child(ProgressIndicator.new().h_full().w(`${pct}%`).rounded(2).bg(tone))))
      .child(div().size(8).rounded_full().bg(tone));
  }

  // The whole credits block above Settings: expanded, the tab strip and the active
  // provider's panel (artboard 03); collapsed, the rail's bar and dot. It draws nothing
  // while no provider has a reading, and the divider rides the same condition.
  creditBlock(t, collapsed) {
    if (collapsed) return this.creditRow(t);
    const tabs = this.creditTabs(t);
    const panel = this.creditPanel(t);
    if (!tabs || !panel) return null;
    return v_flex().id("provider-block").w_full().child(tabs).child(panel);
  }

  // A hairline separates the credits reading from Settings: one is a read-only figure,
  // the other a button. It rides the same condition as the credits row, spans the whole
  // inner width of the footer (the credits block inside keeps its own px 8, so its bar
  // stays narrower, as in the artboard), and its air above (bar -> line, 4 + 6) is wider
  // than below (line -> text, 4 + the row's own).
  creditDivider(t) {
    return h_flex().w_full().pt(6).pb(4).child(div().w_full().h(1).flex_none().bg(t.border));
  }

  // The block leads to the provider's own page (creditsUrl); the window's browser opens
  // it through exec, since herdr has no open-url command.
  openCredits(id = "nan") {
    const { command, args } = openUrlArgv(creditsUrl(id), window()?.platform);
    exec(command, args).catch(() => {});
  }

  button(id, label, action) {
    const t = theme();
    return div().id(id).size(26).flex_none().flex().items_center().justify_center().rounded(6).text_color(t.muted).hover(s => s.bg(t.hover).text_color(t.foreground))
      .on_mouse_down("left", (_e, cx) => cx.stop_propagation()).on_click(action).child(label);
  }
  render() {
    const t = theme();
    const collapsed = narrow();
    if (props()?.footer) {
      const row = (id, icon, label, dim, action) => h_flex().id(id).h(28).px(8).gap(9).items_center().rounded(8)
        .when(collapsed, el => el.relative().w(32).px(0).justify_center().tooltip(label))
        .text_color(dim ? t.dim : t.muted).hover(s => s.bg(t.hover).text_color(t.foreground)).cursor_pointer()
        .on_click(action).child(svg(`mods/workspace-chrome/${icon}.svg`).size(14))
        .when(!collapsed, el => el.child(label));
      const ready = div().size(6).rounded_full().bg(t.accent);
      return v_flex().size_full().bg(t.surface).border_t(1).border_color(t.border).px(8).pt(4).pb(8).text_size(15)
        .when(collapsed, el => el.px(0).items_center())
        .when(Boolean(this.creditBlock(t, collapsed)), el => el.child(this.creditBlock(t, collapsed)).child(this.creditDivider(t)))
        .child(row("settings", "settings", "Settings", false, () => run("app.settings"))
          .when(Boolean(updates().app.ready), el => el.child(collapsed ? ready.absolute().top(5).right(6) : ready)))
        .child(row("machine", "plus", "Add machine", true, () => run("mod.open", { name: "machine-add" })));
    }
    return h_flex().size_full().bg(t.surface).pl(collapsed ? 6 : 14).pr(10).gap(4).items_center().text_size(15.5)
      .when(window()?.platform === "macos" && !window()?.fullscreen && !collapsed, el => el.pl(76))
      .when(!collapsed, el => el.child(h_flex().flex_1().items_center().child(image("mods/workspace-chrome-green/ghosthvj.svg").w(177).h(41))))
      .when(!collapsed, el => el.child(this.button("search", svg("mods/workspace-chrome/search.svg").size(15), () => run("mod.open", { name: "picker" }))))
      // On the macOS rail the traffic lights fill the row; the agents list's » unfolds it.
      .when(!(collapsed && window()?.platform === "macos"), el => el.child(this.button("sidebar-toggle", svg("mods/workspace-chrome/sidebar.svg").size(15), toggleSidebar)));
  }
}
