// Provider meters for the sidebar footer. The credentials this module reads are the
// ones Pi already pays with, taken from Pi's own agent folder: they are used for the
// usage calls and never written, printed or stored anywhere.

export const CREDITS_KEY = "nan.credits";
// The other providers' readings (Codex, Claude), same cache style as CREDITS_KEY.
export const CREDITS_OTHER = "nan.credits.other";
// Which provider's panel is open (a tab id), shared between the mod's copies.
export const CREDITS_ACTIVE = "nan.credits.active";
// The machine and interpreter that answered last time, so the next tick asks there first.
export const CREDITS_ROUTE = "nan.credits.route";
// The usage endpoints allow far more than one query a minute: one a minute is
// plenty for a glance, and leaves room for the two copies of this mod.
export const CREDITS_TICK = 60000;
// While no provider has a reading yet (a cold start, where the Herdr machine and its SSH
// are still coming up) the next question comes back in seconds: `due()` has already spent
// the interval, so waiting a full minute left the meters out until the first retry.
export const CREDITS_RETRY = 5000;
export const CREDITS_EAGER = 6;
// Where Pi keeps the credentials of the session, under home.
export const AGENT_DIRS = [".gentle-shell/agent", ".pi/agent"];

// The brand and the footer are two copies of the same mod and share this module:
// one question per interval, whichever copy asks first.
let askedAt = 0;
export function due(now = Date.now(), wait = CREDITS_TICK) {
  if (now - askedAt < wait - Math.min(5000, wait >> 1)) return false;
  askedAt = now;
  return true;
}

// How long the next question waits: a minute once a reading is on screen, or a few
// seconds while the first one is still missing, bounded so a session with no logged-in
// provider falls back to the minute instead of asking forever.
export function creditsWait(hasReading, tries) {
  return hasReading || tries >= CREDITS_EAGER ? CREDITS_TICK : CREDITS_RETRY;
}

// The brand block and the sidebar footer mount the same mod twice, and the layout marks
// the copy that draws the meters with props.footer. Herdr hands props through `props()`
// and a host may pass the JSON string or nest them, so every shape is walked. Only the
// footer copy polls: the brand draws no meters and, mounted first, it spent the interval
// in `due()`, so the footer kept the empty cache it read at init and the meters only came
// back when a layout change remounted the block.
export function footerCopy(...shapes) {
  const queue = shapes.filter(Boolean);
  const seen = new Set();
  while (queue.length) {
    let value = queue.shift();
    if (typeof value === 'string') {
      if (!value.trim().startsWith('{')) continue;
      try { value = JSON.parse(value); } catch { continue; }
    }
    if (!value || typeof value !== 'object' || seen.has(value)) continue;
    seen.add(value);
    if (value.footer === true) return true;
    for (const item of Object.values(value)) if (item) queue.push(item);
  }
  return false;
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

// The providers Pi is logged into, in tab order, from one parsed auth store
// (S3). Shapes: `{type:"api_key", key}` and `{type:"oauth", access, refresh,
// expires /* ms epoch */, ...}`. A `!command` key is skipped; an OAuth entry
// whose `expires` is in the past is skipped too — a spent session hides that
// provider instead of rotating Pi's refresh token (this module only ever GETs).
// Providers that only hold a pay-per-use API key (`openai` / `anthropic` with
// an api_key) have no usage source and are not shown.
export function providersFromStore(store, now = Date.now()) {
  if (!store || typeof store !== "object") return [];
  const out = [];
  const nan = nanKeyFrom(store);
  if (nan) out.push({ id: "nan", key: nan });
  const oauthAccess = (names) => {
    for (const name of names) {
      const entry = store[name];
      if (!entry || typeof entry !== "object" || entry.type !== "oauth") continue;
      if (typeof name === "string" && name.startsWith("!")) continue;
      const access = entry.access ?? entry.access_token;
      if (typeof access !== "string" || !access) continue;
      if (typeof entry.expires === "number" && entry.expires <= now) continue;
      return { access, entry };
    }
    return null;
  };
  const codex = oauthAccess(["openai-codex", "openai"]);
  if (codex) out.push({ id: "codex", access: codex.access, entry: codex.entry });
  const claude = oauthAccess(["anthropic"]);
  if (claude) out.push({ id: "claude", access: claude.access, entry: claude.entry });
  return out;
}

// The providers of the first agent folder that has any. A missing or unreadable
// store is skipped: the block stays out instead of asking with someone else's account.
export async function localProviders(read, base) {
  for (const dir of AGENT_DIRS) {
    let store = null;
    try {
      const raw = await read(`${base}/${dir}/auth.json`);
      store = raw ? JSON.parse(raw) : null;
    } catch {
      store = null;
    }
    const providers = providersFromStore(store);
    if (providers.length) return providers;
  }
  return [];
}

// The chatgpt account id, from the credential's account_id/accountId field, else
// decoded from the access/id token JWT claim ["https://api.openai.com/auth"].
const B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

function b64urlDecode(text) {
  const clean = String(text).replace(/-/g, "+").replace(/_/g, "/").replace(/=+$/, "");
  let bits = 0;
  let acc = 0;
  const out = [];
  for (const ch of clean) {
    const v = B64.indexOf(ch);
    if (v < 0) return null;
    acc = (acc << 6) | v;
    bits += 6;
    if (bits >= 8) {
      bits -= 8;
      out.push((acc >> bits) & 0xff);
    }
  }
  return new Uint8Array(out);
}

export function jwtAccountId(token) {
  if (typeof token !== "string") return null;
  const part = token.split(".")[1];
  if (!part) return null;
  try {
    const bytes = b64urlDecode(part);
    const json = JSON.parse(new TextDecoder().decode(bytes));
    const claim = json?.["https://api.openai.com/auth"];
    const id = claim?.chatgpt_account_id;
    return typeof id === "string" && id ? id : null;
  } catch {
    return null;
  }
}

// The account header for the Codex usage call: the credential's own field first,
// then the JWT claim on the access token and, failing that, on the id token.
export function codexAccount(entry) {
  if (!entry || typeof entry !== "object") return null;
  const direct = entry.account_id ?? entry.accountId;
  if (typeof direct === "string" && direct) return direct;
  return jwtAccountId(entry.access) ?? jwtAccountId(entry.id_token);
}

// The credits of the current billing period, whatever window was asked for:
// allowance, used, remaining and pack credits, as /v1/usage reports them.
export function creditsFromUsage(data) {
  const c = data?.credits;
  if (!c || typeof c.used !== "number" || typeof c.allowance !== "number") return null;
  return {
    kind: "nan",
    used: c.used,
    allowance: c.allowance,
    remaining: typeof c.remaining === "number" ? c.remaining : c.allowance - c.used,
    packs: typeof c.pack_credits === "number" ? c.pack_credits : 0,
    frozen: Boolean(c.frozen),
    renews: typeof c.period_end === "string" ? c.period_end : null,
    at: Date.now(),
  };
}

// One meter window: a label, how much of it is used (0..100, one decimal) and
// when it resets. A window without a usable percentage draws nothing.
const windowFrom = (label, used, resets) => {
  if (typeof used !== "number" || !Number.isFinite(used)) return null;
  return {
    label,
    pct: Math.round(Math.max(0, Math.min(100, used)) * 10) / 10,
    resets: typeof resets === "string" && resets ? resets : null,
  };
};

// The Codex answer: plan_type plus the 5 h (primary) and week (secondary) rate
// limit windows, each `{ used_percent, resets_at? }`.
export function codexFromUsage(data) {
  const limits = data?.rate_limit;
  const primary = windowFrom("5 h", limits?.primary_window?.used_percent, limits?.primary_window?.resets_at);
  if (!primary) return null;
  const secondary = windowFrom("semana", limits?.secondary_window?.used_percent, limits?.secondary_window?.resets_at);
  return {
    kind: "codex",
    plan: typeof data?.plan_type === "string" && data.plan_type ? data.plan_type : null,
    windows: secondary ? [primary, secondary] : [primary],
    at: Date.now(),
  };
}

// The Claude answer: five_hour, seven_day and (nullable) seven_day_opus, each
// `{ utilization, resets_at? }`. The Opus window rides along only when reported.
export function claudeFromUsage(data) {
  const five = windowFrom("5 h", data?.five_hour?.utilization, data?.five_hour?.resets_at);
  if (!five) return null;
  const windows = [five];
  const week = windowFrom("semana", data?.seven_day?.utilization, data?.seven_day?.resets_at);
  if (week) windows.push(week);
  const opus = windowFrom("Opus", data?.seven_day_opus?.utilization, data?.seven_day_opus?.resets_at);
  if (opus) windows.push(opus);
  return { kind: "claude", plan: null, windows, at: Date.now() };
}

// The raw answers the probe brings back, normalised with the same functions the
// local fetches use (S6): `{"nan": credits, "codex": wham, "claude": usage}` —
// or the old single-provider shape `{"credits": {...}}`, for a probe that predates
// the tabs. Providers without an answer stay out.
export function readingsFromAnswers(answers) {
  if (!answers || typeof answers !== "object") return {};
  const out = {};
  const nanRaw = answers.nan;
  const nan = creditsFromUsage({ credits: nanRaw?.credits ?? nanRaw ?? answers.credits ?? null });
  if (nan) out.nan = nan;
  const codex = codexFromUsage(answers.codex);
  if (codex) out.codex = codex;
  const claude = claudeFromUsage(answers.claude);
  if (claude) out.claude = claude;
  return out;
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
// hold. Every provider's meters run through this same ramp (S5): a 91 % row is red.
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

// The panel's header title: "Credits", "Codex · Plus" or "Claude" (S4, design comment 5v4oehak).
export function readingTitle(r) {
  if (!r) return "";
  if (r.kind === "nan") return "Credits";
  if (r.kind === "codex") {
    return r.plan ? `Codex \u00b7 ${r.plan.charAt(0).toUpperCase()}${r.plan.slice(1)}` : "Codex";
  }
  return "Claude";
}

// The local wall-clock time a window resets at, "HH:MM" (24 h): the figure next to
// the header. A missing or unreadable resets_at draws nothing.
export function resetsText(iso) {
  const t = typeof iso === "string" ? new Date(iso).getTime() : Number.NaN;
  if (!Number.isFinite(t)) return null;
  const d = new Date(t);
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

// The figure on the right of the panel header: NaN shows the numbers, the session
// providers show when the 5 h window resets.
export function panelNum(r) {
  if (!r) return "";
  if (r.kind === "nan") return creditNumbers(r);
  const resets = resetsText(r.windows?.[0]?.resets);
  return resets ? `resets ${resets}` : "";
}

// The whole reading, for the tooltip: "Codex · Plus · 5 h 62% used · semana 18% used ·
// resets 21:30".
export function readingTooltip(r) {
  if (!r) return "";
  if (r.kind === "nan") return creditsTooltip(r);
  const parts = [readingTitle(r)];
  for (const w of r.windows ?? []) parts.push(`${w.label} ${Math.round(w.pct)}% used`);
  const resets = resetsText(r.windows?.[0]?.resets);
  if (resets) parts.push(`resets ${resets}`);
  return parts.join(" \u00b7 ");
}

// Two readings that would draw the same panel: writing shared state re-renders
// every mod, so an unchanged reading writes nothing.
export function sameReading(a, b) {
  if (!a || !b || a.kind !== b.kind) return false;
  if (a.kind === "nan") return sameCredits(a, b);
  if (a.plan !== b.plan || (a.windows?.length ?? 0) !== (b.windows?.length ?? 0)) return false;
  return (a.windows ?? []).every((w, i) => {
    const v = b.windows[i];
    return Boolean(v) && w.label === v.label && w.pct === v.pct && w.resets === v.resets;
  });
}

// Where each provider's panel leads: the page where its usage lives.
export const CREDITS_URL = "https://cloud.nan.builders/dashboard";
export const CREDITS_URLS = {
  nan: "https://cloud.nan.builders/dashboard",
  codex: "https://chatgpt.com/codex/settings/usage",
  claude: "https://claude.ai/settings/usage",
};
export const creditsUrl = (id) => CREDITS_URLS[id] ?? CREDITS_URL;

// The tab strip's order and the active panel: the shared choice wins while the
// provider still has a reading; otherwise the first one with a reading does.
export function activeId(readings, preferred) {
  const ids = ["nan", "codex", "claude"].filter((id) => Boolean(readings?.[id]));
  if (preferred && ids.includes(preferred)) return preferred;
  return ids[0] ?? null;
}

// CODEX_USAGE_URL / CLAUDE_USAGE_URL exist for the tests, the way NAN_USAGE_URL does
// for the probe; without them the real endpoints are used.
const envOverride = (name, fallback) => {
  try {
    const value = globalThis.process?.env?.[name];
    return typeof value === "string" && value ? value : fallback;
  } catch {
    return fallback;
  }
};

// The usage call: a one-day window, since only the period's credits are shown.
export async function fetchCredits(fetchImpl, key, day = new Date()) {
  const date = day.toISOString().slice(0, 10);
  const res = await fetchImpl(`https://api.nan.builders/v1/usage?start_date=${date}&end_date=${date}`, {
    headers: { Authorization: `Bearer ${key}` },
  });
  if (!res.ok) return null;
  return creditsFromUsage(await res.json());
}

// The Codex usage call: a GET with the OAuth access token and, when it could be
// worked out, the chatgpt account id (S4). Only GETs, never a token refresh.
export async function fetchCodexUsage(fetchImpl, access, accountId) {
  const headers = { Authorization: `Bearer ${access}` };
  if (accountId) headers["ChatGPT-Account-Id"] = accountId;
  const res = await fetchImpl(envOverride("CODEX_USAGE_URL", "https://chatgpt.com/backend-api/wham/usage"), { headers });
  if (!res.ok) return null;
  return codexFromUsage(await res.json());
}

// The Claude usage call: a GET with the OAuth access token and the oauth beta header.
export async function fetchClaudeUsage(fetchImpl, access) {
  const res = await fetchImpl(envOverride("CLAUDE_USAGE_URL", "https://api.anthropic.com/api/oauth/usage"), {
    headers: { Authorization: `Bearer ${access}`, "anthropic-beta": "oauth-2025-04-20" },
  });
  if (!res.ok) return null;
  return claudeFromUsage(await res.json());
}

// Every provider the store shows, one fetch each; a provider that fails stays out
// and the rest still show.
export async function fetchProviders(fetchImpl, providers) {
  const out = {};
  for (const p of providers ?? []) {
    try {
      if (p.id === "nan") out.nan = await fetchCredits(fetchImpl, p.key);
      else if (p.id === "codex") out.codex = await fetchCodexUsage(fetchImpl, p.access, codexAccount(p.entry));
      else if (p.id === "claude") out.claude = await fetchClaudeUsage(fetchImpl, p.access);
    } catch {
      // A failed provider keeps its last reading; the others go on.
    }
  }
  return out;
}

// Two readings that would draw the same NaN row: writing shared state re-renders
// every mod, so an unchanged reading writes nothing.
export const sameCredits = (a, b) => Boolean(a && b)
  && ["used", "allowance", "remaining", "packs", "frozen", "renews"].every((k) => a[k] === b[k]);

// Opening a provider's page in the window's own browser: herdr has no open-url
// command, so it goes through exec with each platform's launcher (the app runs on
// the window's machine).
export function openUrlArgv(url, platform) {
  if (platform === "windows") return { command: "cmd", args: ["/c", "start", "", url] };
  if (platform === "macos") return { command: "open", args: [url] };
  return { command: "xdg-open", args: [url] };
}

// Where the session runs is not always where the window runs: Pi lives on one of the
// Herdr machines (Add machine, over SSH). This probe runs there (python3, stdlib only)
// and prints every provider's raw answer as one JSON object — `{"nan": credits,
// "codex": wham, "claude": usage}` — reading each credential from the auth store on
// that machine and never sending one across. NAN_USAGE_URL, CODEX_USAGE_URL and
// CLAUDE_USAGE_URL exist for the tests.
export const REMOTE_PROBE = `import base64, json, os, sys, urllib.request
from datetime import datetime, timezone

KEY_FILES = [".gentle-shell/agent/auth.json", ".pi/agent/auth.json"]

def store():
    for rel in KEY_FILES:
        path = os.path.join(os.path.expanduser("~"), rel)
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception:
            continue
        if isinstance(data, dict):
            return data
    return {}

def get_json(url, headers):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as res:
        return json.load(res)

def jwt_account(token):
    try:
        part = token.split(".")[1]
        part += "=" * (-len(part) % 4)
        payload = json.loads(base64.urlsafe_b64decode(part.encode()).decode())
        return payload.get("https://api.openai.com/auth", {}).get("chatgpt_account_id")
    except Exception:
        return None

def nan_answer(auth):
    env = os.environ.get("NAN_API_KEY")
    entry = auth.get("nan") or next((v for k, v in auth.items() if "nan" in k.lower()), None)
    key = env or (entry.get("key") if isinstance(entry, dict) else None)
    if not isinstance(key, str) or not key or key.startswith("!"):
        return None
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    base = os.environ.get("NAN_USAGE_URL", "https://api.nan.builders/v1/usage")
    return get_json("%s?start_date=%s&end_date=%s" % (base, day, day), {"Authorization": "Bearer " + key})

def fresh_access(auth, name):
    entry = auth.get(name)
    if not isinstance(entry, dict) or entry.get("type") != "oauth":
        return None
    access = entry.get("access") or entry.get("access_token")
    if not isinstance(access, str) or not access:
        return None
    expires = entry.get("expires")
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    if isinstance(expires, (int, float)) and expires <= now_ms:
        return None
    return entry

def codex_answer(auth):
    for name in ("openai-codex", "openai"):
        entry = fresh_access(auth, name)
        if not entry:
            continue
        access = entry.get("access") or entry.get("access_token")
        headers = {"Authorization": "Bearer " + access}
        account = entry.get("account_id") or entry.get("accountId") or jwt_account(access)
        if account:
            headers["ChatGPT-Account-Id"] = account
        return get_json(os.environ.get("CODEX_USAGE_URL", "https://chatgpt.com/backend-api/wham/usage"), headers)
    return None

def claude_answer(auth):
    entry = fresh_access(auth, "anthropic")
    if not entry:
        return None
    access = entry.get("access") or entry.get("access_token")
    return get_json(os.environ.get("CLAUDE_USAGE_URL", "https://api.anthropic.com/api/oauth/usage"),
                    {"Authorization": "Bearer " + access, "anthropic-beta": "oauth-2025-04-20"})

def main():
    auth = store()
    answers = {}
    for name, ask in (("nan", nan_answer), ("codex", codex_answer), ("claude", claude_answer)):
        try:
            data = ask(auth)
            if isinstance(data, dict):
                answers[name] = data.get("credits") if name == "nan" and isinstance(data.get("credits"), dict) else data
        except Exception as exc:
            sys.stderr.write("nan-credits: %s %s\\n" % (name, exc))
    if not answers:
        sys.stderr.write("nan-credits: no provider answered\\n")
        return 1
    print(json.dumps(answers))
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

// Reads every provider's usage by running the probe on the machine where Pi lives,
// through `exec`'s `on`. `known` are the machine names herdr knows; `cache` is the
// route that answered last time ({machine, python}), tried first. Anything that
// fails — an unreachable machine, no interpreter, no credentials, a bad answer —
// moves on, and null means no machine had a reading. The answer normalises through
// readingsFromAnswers, the same functions the local fetches use (S6); `credits`
// keeps the NaN reading under the name the first single-provider probe answered to.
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
      let answers = null;
      try {
        answers = JSON.parse(raw);
      } catch {
        answers = null;
      }
      const readings = readingsFromAnswers(answers);
      if (Object.keys(readings).length) {
        return { readings, credits: readings.nan ?? null, machine, python };
      }
    }
  }
  return null;
}
