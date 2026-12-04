import { View, div, svg } from "gpui-kit";
import { h_flex } from "gpui-base";
import { spaces, agents, theme, run, window, keys, exec, home, shared, setShared } from "herdr";

// How often the host is asked for its load. Every tick redraws the whole window,
// so it stays slower than the figure is worth: the bar is a glance, not a graph.
const TICK = 5000;
// A figure at or above this is high and takes the warning colour, as Ovis counts it.
const HIGH = 85;
// The probe's source, carried inside the mod: a space on another machine runs it
// there through exec's `on`, so nothing has to be installed on that machine.
const PROBE = "#!/usr/bin/env python3\n\"\"\"One line of host load for the Herdr status bar: CPU, memory and disk as percentages.\n\nThe `workspace-status-green` mod runs this through `herdr`'s `exec`: a mod has no\nfilesystem of its own, and the core has no stats command, so the figures have to\ncome from a process. Anything this machine cannot measure is reported as null and\nthe bar leaves that figure out instead of showing a number it does not have.\n\n    metrics.py [folder]     # {\"cpu\": 12.3, \"mem\": 41.8, \"disk\": 63.0}\n\nLinux reads /proc; every other platform asks `psutil` when it is installed.\nDisk is `shutil`'s, so it works wherever Python does.\n\"\"\"\n\nfrom __future__ import annotations\n\nimport json\nimport os\nimport shutil\nimport sys\nimport time\n\n# Seconds between the two /proc/stat samples: long enough to see work, short\n# enough that the mod's timer does not overlap the next run.\nWINDOW = 0.15\n\n\ndef percent(part: float, whole: float) -> float | None:\n    if not whole:\n        return None\n    return round(max(0.0, min(100.0, 100.0 * part / whole)), 1)\n\n\ndef cpu_linux() -> float | None:\n    def sample() -> tuple[int, int]:\n        with open(\"/proc/stat\", encoding=\"utf-8\") as stat:\n            fields = [int(value) for value in stat.readline().split()[1:]]\n        idle = fields[3] + (fields[4] if len(fields) > 4 else 0)\n        return sum(fields), idle\n\n    total_a, idle_a = sample()\n    time.sleep(WINDOW)\n    total_b, idle_b = sample()\n    if total_b <= total_a:\n        return None\n    return percent((total_b - total_a) - (idle_b - idle_a), total_b - total_a)\n\n\ndef mem_linux() -> float | None:\n    facts: dict[str, int] = {}\n    with open(\"/proc/meminfo\", encoding=\"utf-8\") as info:\n        for line in info:\n            name, _, rest = line.partition(\":\")\n            fields = rest.split()\n            if fields:\n                facts[name] = int(fields[0])\n    total = facts.get(\"MemTotal\", 0)\n    available = facts.get(\"MemAvailable\")\n    if available is None:\n        available = facts.get(\"MemFree\", 0) + facts.get(\"Buffers\", 0) + facts.get(\"Cached\", 0)\n    used = total - available\n    return percent(used, total)\n\n\ndef psutil_figures() -> tuple[float | None, float | None]:\n    try:\n        import psutil  # noqa: PLC0415 - optional, and only on the other platforms\n    except ImportError:\n        return None, None\n    return round(psutil.cpu_percent(interval=WINDOW), 1), round(psutil.virtual_memory().percent, 1)\n\n\ndef main() -> int:\n    folder = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] else \"\"\n    # The mod hands over the space's folder as it is written, which is `~/\u2026` under home.\n    folder = os.path.expanduser(folder) if folder else os.path.expanduser(\"~\")\n    cpu = mem = None\n    try:\n        if sys.platform.startswith(\"linux\"):\n            cpu, mem = cpu_linux(), mem_linux()\n        else:\n            cpu, mem = psutil_figures()\n    except Exception:  # noqa: BLE001 - a figure is never worth failing the bar over\n        pass\n    try:\n        usage = shutil.disk_usage(folder)\n        disk = percent(usage.used, usage.total)\n    except OSError:\n        disk = None\n    print(json.dumps({\"cpu\": cpu, \"mem\": mem, \"disk\": disk}))\n    return 0\n\n\nif __name__ == \"__main__\":\n    sys.exit(main())\n";
// A hairline between the bar's groups, as the rest of the chrome separates them.
const divider = (t) => div().w(1).h(12).flex_none().bg(t.border);
// Inside a group the gap is tight; the dividers do the separating.
const GAP = 8;

export default class WorkspaceStatusGreen extends View {
  // The palette key as actually bound, not a hardcoded one; without a
  // binding the hint stays useful ("commands") instead of lying.
  hint(t) {
    const mac = window()?.platform === "macos";
    const mod = { cmd: mac ? "⌘" : "Ctrl+", ctrl: mac ? "⌃" : "Ctrl+", shift: mac ? "⇧" : "Shift+", alt: mac ? "⌥" : "Alt+", option: mac ? "⌥" : "Alt+" };
    const b = keys().find((k) => k.section === "global" && k.action === "app.palette");
    const parts = b && b.keys.endsWith("--") ? [...b.keys.slice(0, -2).split("-"), "-"] : b?.keys.split("-");
    const key = parts && parts.map((p) => mod[p.toLowerCase()] ?? p.toUpperCase()).join("");
    return key ? `${key}  commands` : "commands";
  }

  init(_props, cx) {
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

  render() {
    const t = theme();
    const space = spaces().find(s => s.active);
    const list = agents();
    const needs = list.filter(a => a.status === "blocked").length;
    const where = this.short(space);
    const label = (icon, text) => h_flex().gap(6).items_center().child(svg(`mods/workspace-chrome/${icon}.svg`).size(13)).child(text);
    return h_flex().size_full().px(14).gap(20).items_center().bg(t.surface).border_t(1).border_color(t.border).text_size(11.8).text_color(t.muted)
      .child(label(space?.machine ? "server" : "monitor", space?.machine ?? "This computer"))
      .when(this.hasFigures(), el => el.child(divider(t)).child(this.figures(t)))
      .child(divider(t))
      .child(h_flex().gap(GAP).items_center()
        .when(Boolean(space?.branch), el => el.child(label("branch", space.branch)))
      .child(h_flex().gap(6).items_center().child(div().size(6).rounded(3).bg(t.dim)).child(`${list.length} agents`)
        .when(needs > 0, el => el.child(div().text_color(t.blocked).child(`· ${needs} needs you`))))
      )
      .when(Boolean(where), el => el.child(divider(t)).child(h_flex().gap(GAP).items_center().child(label("folder", where))))
      .child(div().flex_1())
      .child(div().id("palette").text_color(t.dim).on_click(() => run("app.palette")).child(this.hint(t)));
  }
}
