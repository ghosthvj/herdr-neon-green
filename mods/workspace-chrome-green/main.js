import { View, div, image, svg } from "gpui-kit";
import { h_flex, v_flex, Progress, ProgressTrack, ProgressIndicator } from "gpui-base";
import { theme, run, props, window, shared, setShared, updates, layout, home, readTextFile, exec, machines } from "herdr";
import { CREDITS_KEY, CREDITS_URL, CREDITS_ROUTE, CREDITS_TICK, due, nanKey, fetchCredits, remoteCredits, creditColor, creditName, creditNumbers, creditPercent, creditPercentText, creditsTooltip, openUrlArgv, sameCredits } from "./nan-credits.js";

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
  init(_props, cx) {
    // The last reading survives a redraw; the timer is the only thing that pays for a new one.
    this.nanCredits = shared(CREDITS_KEY) ?? null;
    this.refreshCredits(cx);
    cx.timer.every(CREDITS_TICK, cx => this.refreshCredits(cx));
  }

  // Credits come from the NaN usage endpoint, with the key the session already pays with
  // (Pi's own, read from its agent folder). Any failure keeps the last reading and, before
  // the first one, leaves the row out: the footer never shows a guess.
  async refreshCredits(cx) {
    if (this.creditsBusy) return;
    // The brand and the footer are two copies of this mod sharing the module: one
    // question per interval, whichever copy asks first.
    if (!due()) return;
    this.creditsBusy = true;
    try {
      let next = null;
      const key = await nanKey(async path => readTextFile(path), home());
      if (key) next = await fetchCredits(fetch, key);
      // The key can live where the session runs, not where the window runs (a Herdr
      // machine over SSH): the probe asks there and only the figures come back.
      if (!next) {
        const route = shared(CREDITS_ROUTE) ?? {};
        const found = await remoteCredits(exec, machines().map(m => m.name), route);
        if (found) {
          next = found.credits;
          if (found.machine !== route.machine || found.python !== route.python) {
            setShared(CREDITS_ROUTE, { machine: found.machine, python: found.python });
          }
        }
      }
      if (!next || sameCredits(this.nanCredits, next)) return;
      this.nanCredits = next;
      setShared(CREDITS_KEY, next);
      cx.notify();
    } catch {
      // A failed refresh keeps the reading on screen.
    } finally {
      this.creditsBusy = false;
    }
  }

  // "NaN credits" with the numbers on the right and a 3 px bar underneath, above
  // Settings (design/credits-footer, 01-barra-con-rotulo). On the rail, the bar and the dot.
  // Both open NaN's dashboard: the block is a link.
  creditRow(t, collapsed) {
    const c = this.nanCredits;
    if (!c || typeof c.used !== "number") return null;
    const spent = c.frozen || c.remaining <= 0;
    const pct = creditPercent(c);
    // The bar and its figure run green -> yellow -> orange -> red with the percentage;
    // a frozen account is red whatever the figure says.
    const tone = creditColor(spent ? 100 : pct, t);
    const tip = creditsTooltip(c);
    if (collapsed) {
      return v_flex().id("nan-credits").w_full().items_center().pt(4).gap(6).cursor_pointer().role("link")
        .on_click(() => this.openCredits()).tooltip(tip)
        .child(Progress.new("nan-credits-bar").value(pct).accessibility_label(tip).w(32)
          .child(ProgressTrack.new().w(32).h(3).rounded(2).bg(t.border)
            .child(ProgressIndicator.new().h_full().w(`${pct}%`).rounded(2).bg(tone))))
        .child(div().size(8).rounded_full().bg(tone));
    }
    return v_flex().id("nan-credits").w_full().h(48).pt(8).px(8).gap(5).cursor_pointer().role("link")
      .on_click(() => this.openCredits()).tooltip(tip)
      .child(h_flex().w_full().items_center().justify_between().text_size(11.5)
        .child(h_flex().items_center().gap(6)
          .child(image("mods/workspace-chrome-green/nan.png").size(20).flex_none().rounded(3))
          .child(div().text_color(t.muted).child(creditName(c))))
        .child(div().text_color(t.foreground).child(creditNumbers(c))))
      // The bar and its percentage share one line: the bar takes what is left, the
      // figure sits at its end (design part 6218991e59e3).
      .child(h_flex().w_full().items_center().gap(8)
        .child(Progress.new("nan-credits-bar").value(pct).accessibility_label(tip).flex_1()
          .child(ProgressTrack.new().w_full().h(3).rounded(2).bg(t.border)
            .child(ProgressIndicator.new().h_full().w(`${pct}%`).rounded(2).bg(tone))))
        .child(div().flex_none().text_size(11.5).text_color(tone).child(creditPercentText(c))));
  }

  // The block is a link to NaN's dashboard (CREDITS_URL); the window's browser opens it
  // through exec, since herdr has no open-url command.
  openCredits() {
    const { command, args } = openUrlArgv(CREDITS_URL, window()?.platform);
    exec(command, args).catch(() => {});
  }

  // A hairline separates the credits reading from Settings: one is a read-only figure,
  // the other a button. It rides the same condition as the credits row, spans the whole
  // inner width of the footer (the credits block inside keeps its own px 8, so its bar
  // stays narrower, as in the artboard), and its air above (bar -> line, 4 + 6) is wider
  // than below (line -> text, 4 + the row's own).
  creditDivider(t) {
    return h_flex().w_full().pt(6).pb(4).child(div().w_full().h(1).flex_none().bg(t.border));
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
        .when(Boolean(this.creditRow(t, collapsed)), el => el.child(this.creditRow(t, collapsed)).child(this.creditDivider(t)))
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
