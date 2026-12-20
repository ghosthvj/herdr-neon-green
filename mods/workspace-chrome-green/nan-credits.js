// NaN credits for the sidebar footer. The key this module uses is the one Pi
// already pays with, read from Pi's own agent folder: it is used for the usage
// call and never written, printed or stored anywhere.

export const CREDITS_KEY = "nan.credits";
// The machine and interpreter that answered last time, so the next tick asks there first.
export const CREDITS_ROUTE = "nan.credits.route";
// The usage endpoint allows 30 queries a minute per member: one a minute is
// plenty for a glance, and leaves room for the two copies of this mod.
export const CREDITS_TICK = 60000;
// Where Pi keeps the credentials of the session, under home.
export const AGENT_DIRS = [".gentle-shell/agent", ".pi/agent"];

// The brand and the footer are two copies of the same mod and share this module:
// one question per interval, whichever copy asks first.
let askedAt = 0;
export function due(now = Date.now()) {
  if (now - askedAt < CREDITS_TICK - 5000) return false;
  askedAt = now;
  return true;
}

// 14,000 — grouped by thousands without depending on Intl in the mod runtime.
export const count = (n) => String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ",");

// The key stored for the `nan` provider (or the first one named after it).
// A `!command` key is a secret manager Pi resolves itself: not this module's.
export function nanKeyFrom(store) {
  if (!store || typeof store !== "object") return null;
  const entry = store.nan ?? Object.entries(store).find(([name]) => /nan/i.test(name))?.[1];
  const key = entry?.key ?? entry?.apiKey;
  return typeof key === "string" && key && !key.startsWith("!") ? key : null;
}

// The first agent folder that has a key. A missing or unreadable store is
// skipped: the row stays out instead of asking with someone else's account.
export async function nanKey(read, base) {
  for (const dir of AGENT_DIRS) {
    let store = null;
    try {
      const raw = await read(`${base}/${dir}/auth.json`);
      store = raw ? JSON.parse(raw) : null;
    } catch {
      store = null;
    }
    const key = nanKeyFrom(store);
    if (key) return key;
  }
  return null;
}

// The credits of the current billing period, whatever window was asked for:
// allowance, used, remaining and pack credits, as /v1/usage reports them.
export function creditsFromUsage(data) {
  const c = data?.credits;
  if (!c || typeof c.used !== "number" || typeof c.allowance !== "number") return null;
  return {
    used: c.used,
    allowance: c.allowance,
    remaining: typeof c.remaining === "number" ? c.remaining : c.allowance - c.used,
    packs: typeof c.pack_credits === "number" ? c.pack_credits : 0,
    frozen: Boolean(c.frozen),
    renews: typeof c.period_end === "string" ? c.period_end : null,
    at: Date.now(),
  };
}

// The label on the left of the row: the mark and just "NaN" — "credits" and the spent
// notice were too long for the line (design comment gm4aj82y); the bar's colour and the
// percentage carry the state now.
export const creditName = () => "NaN";

// The numbers on the right: "5,640 / 14,000".
export const creditNumbers = (c) => `${count(c.used)} / ${count(c.allowance)}`;

// How much of the allowance is used, 0..100 with one decimal: the same number the
// bar's width and the screen reader's announcement come from.
export function creditPercent(c) {
  const pct = c.allowance > 0 ? (c.used / c.allowance) * 100 : c.used > 0 ? 100 : 0;
  return Math.round(Math.max(0, Math.min(100, pct)) * 10) / 10;
}

// The figure printed at the end of the bar, on the same line: "40%" (design part
// 6218991e59e3). Rounded, since a tenth of a percent is not a glance's business.
export const creditPercentText = (c) => `${Math.round(creditPercent(c))}%`;

// The bar shifts colour with how much of the allowance is spent: it stays green up to
// half the allowance, turns yellow at 70 %, orange at 85 % and the theme's red at 100 %
// (design comment jva571fb, retuned after 40 % read yellow). Green, yellow and red come
// from the theme; orange is the step between them.
export function creditStops(theme = {}) {
  return [
    [0, theme.accent ?? "#39FF14"],
    [50, theme.accent ?? "#39FF14"],
    [70, theme.blocked ?? "#FFE600"],
    [85, "#FF8A00"],
    [100, theme.ansi1 ?? "#FF3B6B"],
  ];
}

const rgb = (value) => {
  const text = String(value).replace("#", "");
  return [0, 2, 4].map((i) => parseInt(text.slice(i, i + 2), 16) || 0);
};

const hexColor = (channels) => `#${channels
  .map((n) => Math.round(Math.max(0, Math.min(255, n))).toString(16).padStart(2, "0"))
  .join("")}`.toUpperCase();

// Linear mix in sRGB between the two stops around `pct`; below 0 and above 100 the ends
// hold.
export function creditColor(pct, theme = {}) {
  const stops = creditStops(theme);
  const value = Math.max(0, Math.min(100, Number.isFinite(pct) ? pct : 0));
  for (let i = 1; i < stops.length; i += 1) {
    const [at, color] = stops[i];
    const [before, prev] = stops[i - 1];
    if (value <= at) {
      const k = at === before ? 0 : (value - before) / (at - before);
      const a = rgb(prev);
      const b = rgb(color);
      return hexColor(a.map((c, j) => c + (b[j] - c) * k));
    }
  }
  return String(stops[stops.length - 1][1]).toUpperCase();
}

// The row as one string, for the tooltip and the tests.
export const creditsLabel = (c) => `${creditName(c)} ${creditNumbers(c)}`;

// The whole reading, for the tooltip.
export function creditsTooltip(c) {
  const parts = [`NaN credits: ${count(c.used)} of ${count(c.allowance)} used this period`,
                 `${count(c.remaining)} left`];
  if (c.packs) parts.push(`${count(c.packs)} in packs`);
  if (c.frozen) parts.push("frozen");
  if (c.renews) parts.push(`renews ${c.renews.slice(0, 10)}`);
  return parts.join(" \u00b7 ");
}

// The usage call: a one-day window, since only the period's credits are shown.
export async function fetchCredits(fetchImpl, key, day = new Date()) {
  const date = day.toISOString().slice(0, 10);
  const res = await fetchImpl(`https://api.nan.builders/v1/usage?start_date=${date}&end_date=${date}`, {
    headers: { Authorization: `Bearer ${key}` },
  });
  if (!res.ok) return null;
  return creditsFromUsage(await res.json());
}

// Two readings that would draw the same row: writing shared state re-renders
// every mod, so an unchanged reading writes nothing.
export const sameCredits = (a, b) => Boolean(a && b)
  && ["used", "allowance", "remaining", "packs", "frozen", "renews"].every((k) => a[k] === b[k]);

// Where the credits block leads: NaN's dashboard, where the balance and the packs live.
export const CREDITS_URL = "https://cloud.nan.builders/dashboard";

// Opening that page in the window's own browser: herdr has no open-url command, so it
// goes through exec with each platform's launcher (the app runs on the window's machine).
export function openUrlArgv(url, platform) {
  if (platform === "windows") return { command: "cmd", args: ["/c", "start", "", url] };
  if (platform === "macos") return { command: "open", args: [url] };
  return { command: "xdg-open", args: [url] };
}

// Where the session runs is not always where the window runs: Pi lives on one of the
// Herdr machines (Add machine, over SSH). This probe runs there (python3, stdlib only)
// and prints the /v1/usage `credits` object as JSON: the key is read and used on that
// machine and never crosses over. NAN_USAGE_URL exists for the tests.
export const REMOTE_PROBE = `import json, os, sys, urllib.request
from datetime import datetime, timezone

KEY_FILES = [".gentle-shell/agent/auth.json", ".pi/agent/auth.json"]

def key():
    env = os.environ.get("NAN_API_KEY")
    if env and not env.startswith("!"):
        return env
    for rel in KEY_FILES:
        path = os.path.join(os.path.expanduser("~"), rel)
        try:
            with open(path, encoding="utf-8") as fh:
                store = json.load(fh)
        except Exception:
            continue
        if not isinstance(store, dict):
            continue
        entry = store.get("nan") or next((v for k, v in store.items() if "nan" in k.lower()), None)
        value = entry.get("key") if isinstance(entry, dict) else None
        if isinstance(value, str) and value and not value.startswith("!"):
            return value
    return None

def main():
    token = key()
    if not token:
        sys.stderr.write("nan-credits: no key\\n")
        return 1
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    base = os.environ.get("NAN_USAGE_URL", "https://api.nan.builders/v1/usage")
    url = "%s?start_date=%s&end_date=%s" % (base, day, day)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    try:
        with urllib.request.urlopen(req, timeout=10) as res:
            data = json.load(res)
    except Exception as exc:
        sys.stderr.write("nan-credits: %s\\n" % exc)
        return 1
    credits = data.get("credits") if isinstance(data, dict) else None
    if not isinstance(credits, dict):
        sys.stderr.write("nan-credits: no credits\\n")
        return 1
    print(json.dumps(credits))
    return 0

if __name__ == "__main__":
    sys.exit(main())
`;

// The machines to ask, the one that answered last time first. `null` is this
// computer, which the local read already tried: herdr-core only asks the named ones.
export function machineOrder(known, cached) {
  const names = [...new Set(known.filter((name) => typeof name === "string" && name))];
  const first = cached && names.includes(cached) ? [cached] : [];
  return [...first, ...names.filter((name) => name !== cached)];
}

// Interpreter names per machine: the one that worked last time first, then the
// neutral order workspace-status uses too.
export function pythonOrder(cached) {
  return [cached, "python3", "python"].filter((name, i, all) => name && all.indexOf(name) === i);
}

// Reads the credits by running the probe on the machine where Pi lives, through
// `exec`'s `on`. `known` are the machine names herdr knows; `cache` is the route
// that answered last time ({machine, python}), tried first. Anything that fails —
// an unreachable machine, no interpreter, no key, a bad answer — moves on, and
// null means no machine had a reading.
export async function remoteCredits(run, known, cache = {}) {
  for (const machine of machineOrder(known, cache?.machine)) {
    for (const python of pythonOrder(cache?.python)) {
      let r = null;
      try {
        r = await run(python, ["-c", REMOTE_PROBE], { on: machine, timeout: 20000 });
      } catch {
        break; // the machine is unreachable: another interpreter will not help
      }
      if (!r || r.code !== 0) continue;
      const raw = String(r.stdout ?? "").trim();
      if (!raw) continue;
      let credits = null;
      try {
        credits = creditsFromUsage({ credits: JSON.parse(raw) });
      } catch {
        credits = null;
      }
      if (credits) return { credits, machine, python };
    }
  }
  return null;
}
