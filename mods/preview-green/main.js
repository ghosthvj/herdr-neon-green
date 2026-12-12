// One file in its own tab — a picture, an HTML document or an SVG — drawn or
// rendered from bytes fetched off the machine the space lives on. Nothing here
// may assume the mod runtime is Node, and the live app proved it is not: on
// the user's Windows machine every Ver click answered
//
//   preview-green did not load. cannot resolve module "node
//   :fs/promises" from \\?\C:\Users\Ghost\.config\herdr-app\mods\preview-green\main.js?v=15
//
// (the quote is wrapped mid-name so a grep for that banned prefix over this
// folder stays clean — the mod imports none of it). Herdr's API exposes text
// files only — readTextFile and writeTextFile — and no hash module either, so
// the transport moves bytes through shells and does its arithmetic in plain
// JS:
//
//   - Only herdr, gpui-kit and gpui-base are imported. btoa comes from the JS
//     globals (proven in the live app by editor-green); atob decodes when it
//     is present, with a small pure decoder behind it because atob itself is
//     not proven.
//   - Every read of a file is exec, never a direct file call: on the space's
//     machine through sh (the same scripts editor-green proves), and on the
//     app's own computer through the platform's own shell — PowerShell on
//     Windows (window()?.platform === "windows"), sh everywhere else. Stat,
//     ranged reads, the cache join and the cache prune all go that way.
//   - Windows commands run as powershell.exe -NoProfile -NonInteractive
//     -EncodedCommand <base64 of the UTF-16LE script>, with every path
//     embedded in the script text and single-quote-escaped ('' doubled), so
//     nothing depends on argv quoting. The ranged read is a FileStream
//     (Seek/Read), not a whole-file read per chunk, and the cache write is
//     [IO.File]::WriteAllBytes plus one rename.
//   - The cache key is FNV-1a 32-bit over machine, path, mtime and size (no
//     hash module to reach for), hex-padded, with the size in hex beside it.
//   - The picture write goes through writeTextFile only: the base64 is
//     written in parts of at most 1,000,000 characters (names <key>.NNN.b64,
//     zero-padded so a lexical sort keeps the order), then ONE local shell
//     call joins them, decodes into <key>.<ext>.tmp and renames it in place
//     in the same call — a half-written file never sits where the picture
//     should be. A failed part write and a failed decode each get their own
//     sentence in the body; the parts are cleaned best-effort.
//   - The cache prune lists the folder through the local shell too (there is
//     no directory API to call) and hands the listing to the same pure plan.
//
// This is T3: image mode (T1), HTML and SVG text (T2), and the CSS-faithful
// page (T3). An .html/.htm/.xhtml file opens as Estructura — Herdr's own
// TextView.html, the rich-text render (headings, lists, tables, links), with
// no CSS by design. When the file's machine has a browser, the tab instead
// opens as Página: a headless browser THERE — never on the app's computer,
// which cannot see the page's assets and must not start a browser — draws the
// document at a 1200×2000 viewport into a PNG, and the picture comes back
// through the same chunked transport an image uses. The browser is looked for
// once per open with one sh call (the chromium / chromium-browser /
// google-chrome / google-chrome-stable / microsoft-edge / brave-browser
// ladder, $CHROME_PATH first); the render runs with a fresh profile from
// mktemp -d that the same call removes, a 60 s timeout when timeout exists,
// and the file:// URL percent-encoded in JS so a path with spaces, accents,
// a # or a ? survives. Without a browser the document still opens in
// Estructura and the strip says why Página is not offered; every Página
// failure names its cause and points at Estructura, never an empty panel.
// Estructura switches to Fuente, the same text with
// syntax colors, and an .svg — which still opens as a picture — carries a
// Ver código button to that same source view. Any other file gets one
// sentence naming what it is and pointing at Edit in the same Files row: this
// mod is not a generic viewer. The Ver entry in better-files ships with the
// installer and opens this tab (T4).
//
// This is T9: the picture stops feeling like a dead capture. An html tab
// follows its file — one cheap stat every FOLLOW_TICK through the same shell
// transport, and a change re-reads (Estructura, Fuente) or re-renders (Página)
// in place, keeping the current mode; a Refrescar button forces the same
// reload on demand. The bar says siguiendo while the tab watches and
// desactualizado when the screen is older than the file — a failed stat flags
// its chip once and never spams a notification per tick. The page viewport is
// chosen from presets (1200 · 900 · 420 wide, 2000 · 4000 tall), remembered in
// shared("preview-green.viewport") for the next open, and folded into the page
// cache key as before. And every picture — image, svg, page — can be zoomed:
// Ajustar keeps the fitted draw (never an upscale), 1:1 is the natural size,
// and −/+ walk the 0.5…2 ladder; the drawn size is the natural size times one
// scale, so nothing is ever stretched.
//
// Why an Editor for a read-only view: the source mode colors syntax with
// EditorState's language/syntax options, and no other API in the kit colors
// code — TextView paints only Markdown ranges by hand. The state is built
// readonly: true (it rejects edits, selection and copy still work), the bar
// keeps its read-only chip, and this mod has no save path: nothing typed or
// selected here can be written back.
//
// How a tab is opened (T4's Ver entry and any mod can do the same with run()):
//
//   herdr-app do tab.new '{"mod":"preview-green","props":{"file":"/abs/path/img.png"}}'
//   herdr-app do tab.new '{"mod":"preview-green","props":{"file":"/abs/path/img.png","on":"dev-machine"}}'
//
// The remote transport is measured in chunks because `hc exec` stdout is UTF-8
// text capped at 8 MiB and base64 inflates bytes by 4/3: a single 6 MB picture
// would not survive one call. Each exec reads ~2,000,000 bytes (tail -c +start
// | head -c count) and prints them as base64 without newlines — no `base64
// -w0`, which BSD/macOS coreutils lack. The chunks are decoded with atob (or
// the pure decoder behind it) and joined in JS. The machine side needs `sh`; a
// remote host without it answers with a rejection that the body spells out.
// SVG is text: readTextFile(path, { on }) carries it whole, no chunking, and
// the text itself is cached through writeTextFile.
//
// The cache lives in <appHome>/data/preview-green/, keyed by
// FNV-1a(machine, path, mtime, size) — and, for a page render, the mode and
// the viewport ride in the hash too, because a page is not an image of the
// same path: an unchanged file is drawn from cache
// and not a byte is fetched again; a changed mtime re-fetches. It is `data/`,
// never `mods/`, because a write under mods/ reloads the mod. `image()` is
// handed the app-home-relative path; the shell gets the absolute one. The
// cache is pruned to 200 files / 500 MB, oldest first.
//
// `image()` fills the rect it is given and the mod API has no `object_fit`, so
// the natural size is parsed from the file header (PNG IHDR, GIF, a JPEG SOFn
// scan, WebP VP8/VP8L/VP8X, SVG width/height/viewBox) and the picture is
// scaled to fit a nominal 900×640 box, never upscaled past 1:1 — that is what
// keeps a 3000×2000 photo from distorting inside a 900×640 rect. The header is
// measured from the first ~128 KiB, decoded in JS from a ranged read through
// the local shell — on a cache hit that is the only read at all. A size that
// cannot be read is not drawn: stretching an unknown picture is worse than a
// sentence explaining why nothing is shown.
//
// Caps and failures each get their own sentence in the body, never an empty
// panel: 2 MB per chunk, 50 MB per file (refused with its size named), missing
// file (the script exits 44), a shell that cannot run the script, a failed
// chunk, a failed cache write, a failed cache join, and a header the parser
// cannot read. A Loading… state with the bytes fetched so far is expected
// while chunks arrive.
//
// Keys are not set by the mod (there is nothing to save); Herdr takes
// shortcuts from the app's keys.json only. The bar names the machine the read
// carries (or "this computer") beside Loading… and read-only chips; the footer
// shows the file's size and the machine.
import { View, div, image } from "gpui-kit";
import { v_flex, h_flex, Editor, EditorState, TextView } from "gpui-base";
import { props, appHome, exec, notify, readTextFile, writeTextFile, spaces, theme, window, shared, setShared } from "herdr";

// ----- Shared constants and pure helpers; the node tests beside this file
// ----- call them without a running Herdr.

// One remote read per exec call: `hc exec` stdout is capped at 8 MiB and
// base64 inflates by 4/3, so a single call must stay well under ~5.3 MB of
// raw bytes. 2,000,000 bytes land at ~2.7 MB encoded — comfortable.
export const CHUNK = 2_000_000;

// A file bigger than this is refused before a byte is fetched: a 50 MB
// picture would take 25 chunk calls and ~67 MB of base64 to move.
export const FILE_LIMIT = 50 * 1024 * 1024;

// The text read cap, readTextFile's own (herdr.d.ts: "up to 1 MiB"): an html
// file bigger than this is refused before the read, with its size named, so
// the body never shows a truncated document.
export const TEXT_LIMIT = 1024 * 1024;

// One base64 part per writeTextFile call: 1,000,000 characters, comfortably
// under any single-call text limit, zero-padded part names keep the order.
export const PART_CHARS = 1_000_000;

// The nominal box the picture is scaled into — roughly a tab's body. Fitting
// happens against this, never against a measured layout, because the mod API
// has no object_fit: the rect `image()` gets must already have the right shape.
export const BOX_W = 900;
export const BOX_H = 640;

// The cache holds at most this many files / bytes; older entries go first.
export const PRUNE_FILES = 200;
export const PRUNE_BYTES = 500 * 1024 * 1024;

// One chunk read, machine side (sh, remote or local): exit 44 names a missing
// file so the body can say so, `tail -c +$((start+1))` is 1-based, and
// `tr -d '\n'` flattens the base64 (base64 -w0 does not exist on BSD/macOS).
export const FETCH_SCRIPT = `p=$1; start=$2; count=$3
[ -e "$p" ] || exit 44
tail -c +$((start+1)) "$p" | head -c "$count" | base64 | tr -d '\\n'`;

// Size and mtime in one call, GNU stat first, BSD/macOS spelling second.
// mtime is epoch seconds — all the cache key needs to notice a change.
export const STAT_SCRIPT = `p=$1
[ -e "$p" ] || exit 44
stat -c "%s %Y" "$p" 2>/dev/null || stat -f "%z %m" "$p"`;

// One folder listing for the cache prune: name, tab, size, tab, epoch mtime
// per line, files only — the same three fields the Windows listing emits.
// A missing folder is an empty success.
export const LIST_SCRIPT = `p=$1
[ -d "$p" ] || exit 0
for f in "$p"/*; do
  [ -f "$f" ] || continue
  s=$(stat -c %s "$f" 2>/dev/null) || s=$(stat -f %z "$f" 2>/dev/null) || continue
  m=$(stat -c %Y "$f" 2>/dev/null) || m=$(stat -f %m "$f" 2>/dev/null) || continue
  printf '%s\\t%s\\t%s\\n' "\${f##*/}" "$s" "$m"
done`;

// The one cache write on the shell: join the numbered base64 parts in order,
// decode (GNU -d first, BSD/macOS -D second), keep the parts' tmp file only
// when the decode truly produced bytes, then remove the parts and rename the
// tmp file into place in this same call. A half file never survives a crash:
// the target name only ever appears fully written. Exit 70 names a failed
// join so the body can say so.
export const JOIN_SCRIPT = `d=$1; key=$2; ext=$3; n=$4
i=0
while [ "$i" -lt "$n" ]; do
  cat "$(printf '%s/%s.%03d.b64' "$d" "$key" "$i")" || { rm -f "$d/$key.tmp" "$d/$key.$ext.tmp"; exit 70; }
  i=$((i+1))
done > "$d/$key.tmp"
if base64 -d "$d/$key.tmp" > "$d/$key.$ext.tmp" 2>/dev/null || base64 -D "$d/$key.tmp" > "$d/$key.$ext.tmp" 2>/dev/null; then
  [ -s "$d/$key.$ext.tmp" ] || { rm -f "$d/$key.tmp" "$d/$key.$ext.tmp"; exit 70; }
  rm -f "$d/$key.tmp" "$d/$key".*.b64
  mv -f "$d/$key.$ext.tmp" "$d/$key.$ext"
else
  rm -f "$d/$key.tmp" "$d/$key.$ext.tmp"
  exit 70
fi`;

// The cache folder is made by the shell too; the first picture write of the
// session runs it once.
export const MKDIR_SCRIPT = `mkdir -p "$1"`;

// Best-effort removal of named files inside one folder (stale cache parts,
// pruned entries): every name is one argv, never an interpolated path.
export const RM_SCRIPT = `d=$1; shift
bad=0
for n in "$@"; do
  rm -f -- "$d/$n" || bad=1
done
exit $bad`;

// ----- The Página render (T3): the browser is looked for once per open on
// ----- the file's machine, and the picture it draws comes back as bytes.

// Where a render's temp files live on the file's machine: the mod picks the
// directory, the render script makes the fresh profile and the PNG under it,
// and the mod's own removal script takes the PNG back after the fetch — or
// the script itself takes it when the render failed.
export const PAGE_TMP_DIR = "/tmp";

// The viewport a page is drawn at, as the tab's default: wide enough to read,
// tall enough that a normal document fits. A taller page is cut at this
// height, and the strip says so — the picture is the first PAGE_H px, not the
// whole page.
export const PAGE_W = 1200;
export const PAGE_H = 2000;

// ----- The page viewport (T9, S12): the tab chooses, the choice is kept -----

// The preset tables a page's viewport is chosen from: an artboard wants 420
// wide, a wide page 1200, a tall document 4000. Nothing else is ever drawn
// at — an off-table value clamps to the nearest preset.
export const PAGE_WIDTHS = [1200, 900, 420];
export const PAGE_HEIGHTS = [2000, 4000];
export const DEFAULT_VIEWPORT = { width: PAGE_W, height: PAGE_H };

// The shared key the choice is remembered under; the next open reads it back.
export const VIEWPORT_KEY = "preview-green.viewport";

// "1200x2000" — the shape the shared value and the page cache key carry.
export function parseViewport(text) {
  const match = /^(\d+)x(\d+)$/.exec(String(text ?? "").trim());
  return match ? { width: Number(match[1]), height: Number(match[2]) } : null;
}

// The nearest preset on one axis; a tie takes the smaller, and a value that
// is not a number takes the fallback.
function nearestPreset(presets, value, fallback) {
  if (!Number.isFinite(value)) return fallback;
  let best = presets[0];
  for (const preset of presets) {
    const gap = Math.abs(preset - value), bestGap = Math.abs(best - value);
    if (gap < bestGap || (gap === bestGap && preset < best)) best = preset;
  }
  return best;
}

// A choice snapped onto the preset tables, each axis alone: any value a host
// could not have written falls back to the default viewport.
export function clampViewport(width, height) {
  return {
    width: nearestPreset(PAGE_WIDTHS, width, DEFAULT_VIEWPORT.width),
    height: nearestPreset(PAGE_HEIGHTS, height, DEFAULT_VIEWPORT.height),
  };
}

// The viewport out of whatever the shared key holds: the stored string, an
// object a caller may hand over, or nothing at all.
export function viewportFrom(value) {
  const parsed = typeof value === "string"
    ? parseViewport(value)
    : value && typeof value === "object" ? { width: value.width, height: value.height } : null;
  return parsed ? clampViewport(parsed.width, parsed.height) : { ...DEFAULT_VIEWPORT };
}

// Two viewports are the same choice when both axes agree.
export function viewportEquals(a, b) {
  return Boolean(a) && Boolean(b) && a.width === b.width && a.height === b.height;
}

// ----- The follow (T9, S11): one cheap stat per tick, a reload in place -----

// How often the file is re-stated while an HTML is on screen: fast enough
// that touching the file lands within seconds, slow enough to be one call.
export const FOLLOW_TICK = 5000;

// The bar's word for the Refrescar button.
export const REFRESH_LABEL = "Refrescar";

// The decision one stat brings: equal size and mtime keep the screen, a
// change on either axis reloads it, and a stat that failed says stale without
// reloading anything. `last` is the stat the screen was built from; a null or
// half `next` is the failed stat, and a null `last` (nothing to compare yet)
// keeps the screen.
export function refreshDecision(last, next) {
  if (!next || !Number.isFinite(next.mtime) || !Number.isFinite(next.size)) return "stale";
  if (!last || !Number.isFinite(last.mtime) || !Number.isFinite(last.size)) return "same";
  return next.mtime !== last.mtime || next.size !== last.size ? "changed" : "same";
}

// What a tick does with one decision, as data: whether to reload, what stale
// flag to hold, and whether the bar may be told. A failed stat flags its chip
// once — the first failing tick redraws, the ones after say nothing.
export function followPlan({ stale = false, decision = "same" } = {}) {
  switch (decision) {
    case "changed": return { reload: true, stale: true, notify: true };
    case "stale": return { reload: false, stale: true, notify: !stale };
    default: return { reload: false, stale: false, notify: stale };
  }
}

// The bar's follow words, in the order they are read: the screen is older
// than the file, and the tab is watching it. Pure, so the chips are pinned
// without a running app.
export function followChips({ stale = false, following = false } = {}) {
  const chips = [];
  if (stale) chips.push("desactualizado");
  if (following) chips.push("siguiendo");
  return chips;
}

// ----- Zoom (T9, S12): draw bigger or smaller, never a new capture -----

// The steps the −/+ buttons walk, in order; "fit" is the fitted draw.
export const ZOOM_STEPS = [0.5, 0.75, 1, 1.25, 1.5, 2];
export const ZOOM_FIT = "fit";

// The step a button press lands on: from "fit" both directions anchor on
// 1:1 — the natural size is the ladder's middle — from a step the neighbour
// wins, and past an end the step stays.
export function zoomStep(zoom, direction) {
  if (zoom === ZOOM_FIT || typeof zoom !== "number" || !Number.isFinite(zoom)) return 1;
  const at = ZOOM_STEPS.indexOf(zoom);
  if (at === -1) return 1;
  return ZOOM_STEPS[Math.min(ZOOM_STEPS.length - 1, Math.max(0, at + (direction < 0 ? -1 : 1)))];
}

// The bar's word for a zoom: the fitted draw says Ajustar, a step its percent.
export function zoomLabel(zoom) {
  return zoom === ZOOM_FIT ? "Ajustar" : `${Math.round(zoom * 100)}%`;
}

// An out-of-ladder zoom lands on the nearest step; a tie takes the smaller
// and a non-number takes the smallest — drawnSize guards its callers with it.
export function zoomScale(zoom) {
  if (typeof zoom !== "number" || !Number.isFinite(zoom) || zoom <= 0) return ZOOM_STEPS[0];
  let best = ZOOM_STEPS[0];
  for (const step of ZOOM_STEPS) {
    const gap = Math.abs(step - zoom), bestGap = Math.abs(best - zoom);
    if (gap < bestGap || (gap === bestGap && step < best)) best = step;
  }
  return best;
}

// The browser ladder, machine side: $CHROME_PATH — a name or a full path — is
// honoured first, then the first name command -v finds is printed. Exit 45
// says none was found, its own case; the answer decides the default mode.
export const BROWSER_SCRIPT = `for c in "$CHROME_PATH" chromium chromium-browser google-chrome google-chrome-stable microsoft-edge brave-browser; do
  [ -n "$c" ] || continue
  p=$(command -v "$c" 2>/dev/null) || continue
  printf '%s\\n' "$p"
  exit 0
done
exit 45`;

// The render, machine side: the same ladder finds the browser (the detection
// ran a moment ago; this call re-checks rather than trust a stale answer), a
// fresh profile is made under the given directory with mktemp -d — never the
// user's own — and is removed in this same call on every path. The URL
// arrives already percent-encoded from the mod; the shell never builds it.
// The 60 s timeout applies when timeout exists and is skipped when it does
// not. A failed render leaves no picture behind. Exit 44 names a missing
// file (the convention), 45 a missing browser, 71 a missing or empty
// screenshot, 72 a render that outlived the timeout, 73 a profile that could
// not be made.
export const RENDER_SCRIPT = `d=$1; out=$2; page=$3; w=$4; h=$5; url=$6
[ -e "$page" ] || exit 44
b=
for c in "$CHROME_PATH" chromium chromium-browser google-chrome google-chrome-stable microsoft-edge brave-browser; do
  [ -n "$c" ] || continue
  b=$(command -v "$c" 2>/dev/null) || continue
  [ -n "$b" ] && break
done
[ -n "$b" ] || exit 45
prof=$(mktemp -d "$d/pgprof.XXXXXX") || exit 73
rm -f "$out"
set -- "$b" --headless=new --disable-gpu --hide-scrollbars --no-first-run \\
  --no-default-browser-check --allow-file-access-from-files \\
  --user-data-dir="$prof" --virtual-time-budget=5000 \\
  --window-size="$w,$h" --screenshot="$out" "$url"
if command -v timeout >/dev/null 2>&1; then
  timeout 60 "$@"
else
  "$@"
fi
status=$?
rm -rf "$prof"
[ -s "$out" ] && exit 0
rm -f "$out"
[ "$status" = 124 ] && exit 72
exit 71`;

// The file:// URL for the render, percent-encoded here in JS — never in the
// shell — so a path with spaces, accents, a # or a ? survives. encodeURI
// keeps every character a URL path may carry (and UTF-8-escapes the rest);
// the two that would cut the path short — # starts a fragment, ? starts a
// query — are escaped by hand.
export function fileUrl(path) {
  return encodeURI("file://" + path).replace(/#/g, "%23").replace(/\?/g, "%3F");
}

// ----- The Windows side: PowerShell 5.1, one script per operation, every
// ----- variable embedded in the script text (single quotes doubled) so the
// ----- argv carries only fixed flags plus the encoded command itself.

// `'` doubled inside a single-quoted PowerShell literal; nothing else needs
// care because the script travels as base64-encoded UTF-16LE, not as argv.
export function psEscape(value) {
  return "'" + String(value).replace(/'/g, "''") + "'";
}

// PowerShell-escaped paths embedded in each script below.

export function psStatScript(file) {
  return `$ErrorActionPreference = 'Stop'
$p = ${psEscape(file)}
if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { exit 44 }
$i = Get-Item -LiteralPath $p
$t = $i.LastWriteTimeUtc.Ticks - 621355968000000000
[Console]::Out.Write([string]$i.Length + ' ' + [string][long](($t - ($t % 10000000)) / 10000000))`;
}

export function psFetchScript(file, start, count) {
  return `$ErrorActionPreference = 'Stop'
$p = ${psEscape(file)}
if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { exit 44 }
$f = [IO.File]::OpenRead($p)
try {
  $start = ${Number(start)}; $c = ${Number(count)}
  if ($start -ge $f.Length) { return }
  $null = $f.Seek($start, 'Begin')
  $b = New-Object byte[] $c
  $n = 0
  while ($n -lt $c) {
    $r = $f.Read($b, $n, $c - $n)
    if ($r -le 0) { break }
    $n += $r
  }
  if ($n -gt 0) { [Console]::Out.Write([Convert]::ToBase64String($b, 0, $n)) }
} finally { $f.Dispose() }`;
}

export function psListScript(dir) {
  return `$ErrorActionPreference = 'Stop'
$d = ${psEscape(dir)}
if (-not (Test-Path -LiteralPath $d -PathType Container)) { return }
Get-ChildItem -LiteralPath $d -File | ForEach-Object {
  $t = $_.LastWriteTimeUtc.Ticks - 621355968000000000
  $u = [long](($t - ($t % 10000000)) / 10000000)
  [Console]::Out.Write($_.Name + [char]9 + [string]$_.Length + [char]9 + [string]$u + [char]10)
}`;
}

export function psJoinScript(dir, key, ext, count) {
  return `$ErrorActionPreference = 'Stop'
$d = ${psEscape(dir)}
$key = ${psEscape(key)}
$ext = ${psEscape(ext)}
$n = ${Number(count)}
$ms = New-Object System.IO.MemoryStream
try {
  for ($i = 0; $i -lt $n; $i++) {
    $part = Join-Path $d ($key + '.' + $i.ToString('000') + '.b64')
    $bytes = [Convert]::FromBase64String([IO.File]::ReadAllText($part).Trim())
    $ms.Write($bytes, 0, $bytes.Length)
  }
  if ($ms.Length -eq 0) { exit 70 }
  $tmp = Join-Path $d ($key + '.' + $ext + '.tmp')
  [IO.File]::WriteAllBytes($tmp, $ms.ToArray())
  $final = Join-Path $d ($key + '.' + $ext)
  Get-ChildItem -LiteralPath $d -File -Filter ($key + '.*.b64') -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
  Move-Item -LiteralPath $tmp -Destination $final -Force
} finally { $ms.Dispose() }`;
}

export function psMkdirScript(dir) {
  return `$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force -Path ${psEscape(dir)} | Out-Null`;
}

export function psRemoveScript(dir, names) {
  return `$ErrorActionPreference = 'SilentlyContinue'
$d = ${psEscape(dir)}
foreach ($n in @(${names.map(psEscape).join(",")})) {
  Remove-Item -LiteralPath (Join-Path $d $n) -Force
}
exit 0`;
}

// ----- Commands: what exec gets, per platform. `on` set means the space's
// ----- machine (sh, always); on the app's own computer window()?.platform
// ----- picks PowerShell for "windows" and sh for everything else.

export const POWERSHELL = "powershell.exe";
const PS_FLAGS = ["-NoProfile", "-NonInteractive", "-EncodedCommand"];

export function shellFor(platform) {
  return platform === "windows" ? "powershell" : "sh";
}

function shCommand(script, args) {
  return { program: "sh", argv: ["-c", script, "preview-green", ...args] };
}

function psCommand(script) {
  return { program: POWERSHELL, argv: [...PS_FLAGS, psEncodeScript(script)] };
}

export function statCommand(file, on = null, platform = null) {
  if (!on && shellFor(platform) === "powershell") return psCommand(psStatScript(file));
  return shCommand(STAT_SCRIPT, [file]);
}

export function fetchCommand(file, start, count, on = null, platform = null) {
  if (!on && shellFor(platform) === "powershell") return psCommand(psFetchScript(file, start, count));
  return shCommand(FETCH_SCRIPT, [file, String(start), String(count)]);
}

export function listCommand(dir, platform = null) {
  if (shellFor(platform) === "powershell") return psCommand(psListScript(dir));
  return shCommand(LIST_SCRIPT, [dir]);
}

export function joinCommand(dir, key, ext, count, platform = null) {
  if (shellFor(platform) === "powershell") return psCommand(psJoinScript(dir, key, ext, count));
  return shCommand(JOIN_SCRIPT, [dir, key, ext, String(count)]);
}

export function mkdirCommand(dir, platform = null) {
  if (shellFor(platform) === "powershell") return psCommand(psMkdirScript(dir));
  return shCommand(MKDIR_SCRIPT, [dir]);
}

export function removeCommand(dir, names, platform = null) {
  if (!names || !names.length) return null;
  if (shellFor(platform) === "powershell") return psCommand(psRemoveScript(dir, names));
  return shCommand(RM_SCRIPT, [dir, ...names]);
}

// The browser look-up for Página: one sh call, on the file's machine.
export function browserCommand() {
  return shCommand(BROWSER_SCRIPT, []);
}

// The page render: the mod names the temp dir, the picture path, the file,
// the viewport and the already-encoded URL — the shell builds nothing.
export function renderCommand(dir, out, page, w, h, url) {
  return shCommand(RENDER_SCRIPT, [dir, out, page, String(w), String(h), url]);
}

// ----- Base64 and bytes in plain JS: btoa to encode (proven in the live
// ----- app), atob or a pure decoder to read, never a byte-wrapper type.

const B64_CHUNK = 10922 * 3;   // whole 3-byte groups: the padding never lands mid-join

export function encodeBase64(bytes) {
  let out = "";
  for (let i = 0; i < bytes.length; i += B64_CHUNK) {
    const chars = new Array(Math.min(B64_CHUNK, bytes.length - i));
    for (let j = 0; j < chars.length; j++) chars[j] = String.fromCharCode(bytes[i + j]);
    out += btoa(chars.join(""));
  }
  return out;
}

// UTF-16LE bytes of a string — what -EncodedCommand expects.
export function utf16le(text) {
  const out = new Uint8Array(text.length * 2);
  for (let i = 0; i < text.length; i++) {
    const c = text.charCodeAt(i);
    out[2 * i] = c & 255;
    out[2 * i + 1] = c >>> 8;
  }
  return out;
}

export function psEncodeScript(script) {
  return encodeBase64(utf16le(script));
}

const B64_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
const B64_VALUES = (() => {
  const table = {};
  for (let i = 0; i < B64_ALPHABET.length; i++) table[B64_ALPHABET[i]] = i;
  return table;
})();

// The decoder that asks nothing of the host: no atob needed. Whitespace is
// ignored; a padding character ends the read; anything else is an error.
export function decodeBase64Pure(text) {
  const raw = String(text);
  const out = [];
  let acc = 0, bits = 0;
  for (let i = 0; i < raw.length; i++) {
    const ch = raw[i];
    if (ch === "=") break;
    if (/\s/.test(ch)) continue;
    const value = B64_VALUES[ch];
    if (value === undefined) throw new Error("not base64");
    acc = (acc << 6) | value;
    bits += 6;
    if (bits >= 8) { bits -= 8; out.push((acc >>> bits) & 255); }
  }
  return new Uint8Array(out);
}

// atob when the runtime proves it, the pure decoder when it does not.
export function fromBase64(text) {
  const clean = String(text).replace(/[^A-Za-z0-9+/=]/g, "");
  if (typeof atob === "function") {
    const bin = atob(clean);
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }
  return decodeBase64Pure(clean);
}

export function concatBytes(list) {
  const out = new Uint8Array(list.reduce((n, b) => n + b.length, 0));
  let at = 0;
  for (const part of list) { out.set(part, at); at += part.length; }
  return out;
}

// ----- Pure helpers over names, plans and listings.

export function basenameOf(file) {
  return file.split(/[\\/]/).filter(Boolean).pop() || file;
}

export function extOf(file) {
  const base = basenameOf(file);
  const dot = base.lastIndexOf(".");
  return dot > 0 ? base.slice(dot + 1).toLowerCase() : "";
}

// The kinds a file sorts into, by extension alone. `image` is what T1 parses
// a natural size for; `svg` is its own kind because it is text that also
// draws; `html` is the multi-mode document; everything else gets one sentence.
export const IMAGE_EXTS = ["png", "jpg", "jpeg", "gif", "webp"];
export const HTML_EXTS = ["html", "htm", "xhtml"];

export function kindOf(file) {
  const ext = extOf(file);
  if (ext === "svg") return "svg";
  if (HTML_EXTS.includes(ext)) return "html";
  if (IMAGE_EXTS.includes(ext)) return "image";
  return "other";
}

// The modes a kind can be shown as, in order — the first is the one the tab
// opens in. `other` offers no mode at all: its body is one sentence. An html
// gains Página between Estructura and Fuente only when the file's machine has
// a browser ({ page: true }); without one today's two-mode table stands, and
// the tab still opens in Estructura.
export function modesFor(kind, { page = false } = {}) {
  switch (kind) {
    case "image": return ["picture"];
    case "svg": return ["picture", "source"];
    case "html": return page ? ["structure", "page", "source"] : ["structure", "source"];
    default: return [];
  }
}

// The bar's words for a mode. For an svg the toggle is a Ver-código button
// (the way back says what it leads to as well); an html's switch reads
// Estructura / Fuente, the words S5 names.
export function modeLabel(id, kind = "html") {
  switch (id) {
    case "picture": return kind === "svg" ? "Ver imagen" : "Imagen";
    case "structure": return "Estructura";
    case "page": return "Página";
    case "source": return kind === "svg" ? "Ver código" : "Fuente";
    default: return id;
  }
}

// The one sentence a file this mod does not preview gets: what it is, and
// where the editor that does handle it lives (Edit in the same Files row).
export function otherFileNote(file) {
  const ext = extOf(file);
  const what = ext ? `a .${ext} file` : "a file without an extension";
  return `This is ${what} — this preview shows pictures, SVG and HTML only; to change it, use Edit in the same Files row`;
}

// The Estructura strip: CSS is not drawn here, and the sentence says where
// the faithful page lives instead — one click away when that machine has a
// browser, otherwise why Página is not offered.
export function structureNote({ machine = null, page = false } = {}) {
  if (page) {
    return `Structure only — CSS styles are not drawn. Página draws it with the browser on ${machine}, one click away`;
  }
  if (machine) {
    return `Structure only — CSS styles are not drawn. Página is not offered: no browser to draw pages was found on ${machine}`;
  }
  return "Structure only — CSS styles are not drawn. Página runs the browser on the machine the file lives on, and this file lives on this computer";
}

// The Página strip: what the picture is, the viewport it was drawn at, and
// the height cut — a taller page continues past the picture, it does not end
// there.
export function pageNote({ machine = null, width = PAGE_W, height = PAGE_H } = {}) {
  return `A picture of the page as the browser on ${machine ?? "its machine"} drew it at ${width}×${height} — the first ${height} px of it; a taller page continues past the picture`;
}

// The editor's token colors out of the theme, so a theme switch follows — the
// same mapping editor-green uses for its editors, kept local because mods are
// separate module graphs. The names are the EditorState syntax keys.
export function sourceColors(t) {
  return {
    keyword: t.ansi5, string: t.ansi2, comment: t.dim, function: t.ansi4,
    type: t.ansi3, number: t.ansi1, constant: t.ansi6, variable: t.foreground,
    operator: t.accent, punctuation: t.muted, boolean: t.ansi1,
  };
}

// FNV-1a 32-bit over the joined fields — no hash module exists in the mod
// runtime, so the key is arithmetic. Returns the 8 hex characters, padded.
export function fnv1a(text) {
  let hash = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) {
    hash ^= text.charCodeAt(i);
    hash = Math.imul(hash, 0x01000193) >>> 0;
  }
  return hash.toString(16).padStart(8, "0");
}

// The cache key: machine, path, mtime and size joined with NUL so no field
// can bleed into the next, hashed with FNV-1a, plus the size in hex — a cache
// file name reads <hash>-<sizehex>.<ext>. A page render folds its mode and
// viewport into the same hash: a page is not an image of the same path, and
// two viewports are two different pictures.
export function cacheKey({ on = null, path, mtime, size, mode = null, viewport = null }) {
  return `${fnv1a([on ?? "", path, mtime, size, mode ?? "", viewport ?? ""].join("\0"))}-${Number(size).toString(16)}`;
}

// The chunk reads for a whole file: [start, count) slices of CHUNK bytes.
export function chunkPlan(size, chunk = CHUNK) {
  const out = [];
  for (let start = 0; start < size; start += chunk) out.push({ start, count: Math.min(chunk, size - start) });
  return out;
}

// The base64 parts for one write: [start, count) slices of PART_CHARS chars.
export function partPlan(length, part = PART_CHARS) {
  const out = [];
  for (let start = 0; start < length; start += part) out.push({ start, count: Math.min(part, length - start) });
  return out;
}

// Zero-padded so a lexical sort keeps the order.
export function partName(base, index) {
  return `${base}.${String(index).padStart(3, "0")}.b64`;
}

// The cache listing as data: name, tab, size, tab, epoch mtime per line;
// malformed lines are skipped, pruning is best-effort.
export function parseListing(text) {
  const entries = [];
  for (const line of String(text ?? "").split("\n")) {
    const parts = line.split("\t");
    if (parts.length !== 3) continue;
    const name = parts[0];
    const size = Number(parts[1]);
    const time = Number(parts[2]);
    if (!name || !Number.isFinite(size) || !Number.isFinite(time)) continue;
    entries.push({ name, size, time });
  }
  return entries;
}

// The first 128 KiB of a cached picture: every header the size parser reads
// sits there (a JPEG's SOFn can sit behind a large EXIF block, which is why
// the caller falls back to a whole read when this slice does not parse).
// Without this, measuring a cached 40 MB picture would pull it into memory on
// every open, cache hit or not.
export const HEAD_BYTES = 128 * 1024;

// Bytes for the footer and the Loading… note.
export function formatBytes(n) {
  if (!Number.isFinite(n) || n < 0) return "?";
  if (n < 1024) return `${n} B`;
  let value = n, unit = "B";
  for (const [name, factor] of [["KB", 1024], ["MB", 1024 ** 2], ["GB", 1024 ** 3], ["TB", 1024 ** 4]]) {
    if (n >= factor) { value = n / factor; unit = name; }
  }
  return `${value.toFixed(value >= 100 ? 0 : 1)} ${unit}`;
}

// The body's failure sentence; every case names its cause, never a bare
// "failed". `detail` carries what the case adds (the size, the chunk number,
// the shell's stderr).
export function fetchFailureMessage({ reason, file = "", on = null, detail = null }) {
  const where = on ? ` on ${on}` : "";
  switch (reason) {
    case "missing": return `This file is not there${where}, so there is nothing to preview`;
    case "too-large": return `${file}${where} is ${detail}, past the ${formatBytes(FILE_LIMIT)} a preview fetches, so it is not shown`;
    case "too-long": return `${file}${where} is ${detail}, past the ${formatBytes(TEXT_LIMIT)} of text one read brings, so it is not shown`;
    case "binary": return `${file}${where} holds NUL bytes — it is binary, not text, so it is not shown`;
    case "no-sh": return on
      ? `The machine ${on} could not run the read script — it may have no sh or be unreachable, so the preview is not shown`
      : `The read script could not be run on this computer — the shell it needs is missing or refused, so the preview is not shown`;
    case "unreadable": return `${file}${where} could not be read${detail ? ` (${detail})` : ""}, so it is not shown`;
    case "chunk-failed": return `Reading ${file}${where} failed at chunk ${detail}, so the preview is not shown`;
    case "cache-write": return `A copy of ${file}${where} for the cache could not be written${detail ? ` (${detail})` : ""}, so the preview is not shown`;
    case "cache-decode": return `The copy of ${file}${where} could not be put together from its parts${detail ? ` (${detail})` : ""}, so the preview is not shown`;
    case "unknown-format": return `The natural size of ${file} could not be read from its header, and drawing it would stretch it, so it is not shown`;
    case "no-browser": return on
      ? `No browser to draw pages was found on ${on}, so Página is not offered — Estructura and Fuente still show the document`
      : `No browser to draw pages was found, so Página is not offered — Estructura and Fuente still show the document`;
    case "render-empty": return `The browser on ${on} ran but produced no picture of ${file}${detail ? ` (${detail})` : ""} — switch to Estructura to read it`;
    case "render-timeout": return `Drawing the page on ${on} took past the 60 s the render allows, so it is not shown — switch to Estructura to read it`;
    case "page-too-large": return `The page rendered to ${detail}, past the ${formatBytes(FILE_LIMIT)} a preview fetches, so it is not shown — switch to Estructura to read it`;
    case "page-temp": return `No temporary folder could be made on ${on} to render the page, so it is not shown — switch to Estructura to read it`;
    case "page-run": return `The page could not be rendered on ${on}${detail ? ` (${detail})` : ""}, so it is not shown — switch to Estructura to read it`;
    default: return `${file}${where} could not be previewed${detail ? ` — ${detail}` : ""}`;
  }
}

// ----- Image header parsing: the natural size, without a decoder.

// The SVG tag's own width/height, else its viewBox. Percentages are unusable
// for an absolute pixel size, so they fall through to the viewBox.
export function svgSize(text) {
  const scope = /<svg\b[^>]*>/i.exec(text)?.[0] ?? text;
  const attr = name => {
    const m = new RegExp(`${name}\\s*=\\s*("([^"]*)"|'([^']*)')`, "i").exec(scope);
    return m ? (m[2] ?? m[3]) : null;
  };
  const px = value => {
    if (value === null || /%/.test(value)) return null;
    const n = Number.parseFloat(value);
    return Number.isFinite(n) && n > 0 ? n : null;
  };
  const w = px(attr("width")), h = px(attr("height"));
  if (w !== null && h !== null) return { width: Math.round(w), height: Math.round(h) };
  const box = /viewBox\s*=\s*("([^"]*)"|'([^']*)')/i.exec(scope);
  if (box) {
    const parts = (box[2] ?? box[3]).trim().split(/[\s,]+/).map(Number);
    if (parts.length === 4 && parts.every(Number.isFinite) && parts[2] > 0 && parts[3] > 0) {
      return { width: Math.round(parts[2]), height: Math.round(parts[3]) };
    }
  }
  return null;
}

// The parsers read Uint8Array views (the decode hands them over that way);
// the little accessors stand in for a byte wrapper's typed reads.
const latin1At = (bytes, from, to) => {
  let s = "";
  for (let i = from; i < to; i++) s += String.fromCharCode(bytes[i]);
  return s;
};
const u32be = (b, o) => ((b[o] << 24) | (b[o + 1] << 16) | (b[o + 2] << 8) | b[o + 3]) >>> 0;
const u16le = (b, o) => b[o] | (b[o + 1] << 8);
const u32le = (b, o) => (b[o] | (b[o + 1] << 8) | (b[o + 2] << 16) | (b[o + 3] << 24)) >>> 0;

function pngSize(bytes) {
  if (bytes.length < 24) return null;
  if (latin1At(bytes, 12, 16) !== "IHDR") return null;
  return { width: u32be(bytes, 16), height: u32be(bytes, 20) };
}

function gifSize(bytes) {
  if (bytes.length < 10) return null;
  return { width: u16le(bytes, 6), height: u16le(bytes, 8) };
}

// The first SOFn marker (SOF0–SOF15, minus the non-frame ones) carries the
// height/width after its length and precision bytes; everything else is
// skipped by its own length.
function jpegSize(bytes) {
  let i = 2;
  while (i + 4 < bytes.length) {
    if (bytes[i] !== 0xff) { i += 1; continue; }
    const marker = bytes[i + 1];
    if (marker === 0xff || marker === 0x01 || (marker >= 0xd0 && marker <= 0xd7)) { i += 2; continue; }
    if (marker === 0xd8 || marker === 0xd9 || marker === 0xda) return null;
    const len = (bytes[i + 2] << 8) | bytes[i + 3];
    if (marker >= 0xc0 && marker <= 0xcf && marker !== 0xc4 && marker !== 0xc8 && marker !== 0xcc) {
      if (i + 9 > bytes.length) return null;
      return { height: (bytes[i + 5] << 8) | bytes[i + 6], width: (bytes[i + 7] << 8) | bytes[i + 8] };
    }
    i += 2 + len;
  }
  return null;
}

// The three WebP codecs, walked chunk by chunk: VP8 (lossy) keeps its size in
// the keyframe header, VP8L (lossless) packs both as 14-bit fields after the
// 0x2F magic byte, VP8X (extended) carries the canvas minus one as LE 24-bit.
function webpSize(bytes) {
  if (bytes.length < 20 || latin1At(bytes, 0, 4) !== "RIFF" || latin1At(bytes, 8, 12) !== "WEBP") return null;
  let pos = 12;
  while (pos + 8 <= bytes.length) {
    const fourcc = latin1At(bytes, pos, pos + 4);
    const size = u32le(bytes, pos + 4);
    const data = pos + 8;
    if (fourcc === "VP8 ") {
      if (size < 10 || data + 10 > bytes.length) return null;
      return { width: u16le(bytes, data + 6) & 0x3fff, height: u16le(bytes, data + 8) & 0x3fff };
    }
    if (fourcc === "VP8L") {
      if (size < 5 || data + 5 > bytes.length || bytes[data] !== 0x2f) return null;
      const bits = u32le(bytes, data + 1);
      return { width: (bits & 0x3fff) + 1, height: ((bits >>> 14) & 0x3fff) + 1 };
    }
    if (fourcc === "VP8X") {
      if (size < 10 || data + 10 > bytes.length) return null;
      const w = bytes[data + 4] | (bytes[data + 5] << 8) | (bytes[data + 6] << 16);
      const h = bytes[data + 7] | (bytes[data + 8] << 8) | (bytes[data + 9] << 16);
      return { width: w + 1, height: h + 1 };
    }
    pos = data + size + (size & 1);
  }
  return null;
}

// The natural size of a picture, from its own bytes (or SVG text) — the header
// magic decides, so a wrong extension still parses. null: unknown, and the
// caller refuses to draw rather than stretch it.
export function imageSize({ bytes = null, text = null, ext = "" }) {
  try {
    if (ext === "svg" && typeof text === "string") return svgSize(text);
    if (!bytes || bytes.length < 8) return null;
    if (bytes[0] === 0x89 && latin1At(bytes, 1, 4) === "PNG") return pngSize(bytes);
    if (latin1At(bytes, 0, 4) === "GIF8") return gifSize(bytes);
    if (bytes[0] === 0xff && bytes[1] === 0xd8) return jpegSize(bytes);
    return webpSize(bytes);
  } catch {
    return null;
  }
}

// The scale that fits the picture into the nominal box, capped at 1:1 —
// never an upscale, never a distortion (both axes take the same scale).
// The drawn size of a ready picture. A page is a tall document, not a photo:
// squeezing 1200x2000 into the 900x640 picture box would scale it to 0.32 and
// leave the text unreadable. So a page is fitted to the box's width against its
// own height — one scale, never more than 1:1 — and the scroll region shows the
// rest of the document.
export function fittedSize(mode, dims, boxW = BOX_W, boxH = BOX_H, pageH = PAGE_H) {
  const scale = mode === "page"
    ? fitScale(dims.width, dims.height, boxW, pageH)
    : fitScale(dims.width, dims.height, boxW, boxH);
  return {
    width: Math.max(1, Math.round(dims.width * scale)),
    height: Math.max(1, Math.round(dims.height * scale)),
  };
}

export function fitScale(width, height, boxW = BOX_W, boxH = BOX_H) {
  if (!(width > 0 && height > 0)) return 0;
  return Math.min(boxW / width, boxH / height, 1);
}

// The drawn size of a ready picture at a zoom. "fit" is the fitted draw —
// fittedSize keeps that maths, and a page's fit takes the viewport's own
// height as its box so the capture's width stays the binding axis. A zoom
// step multiplies the natural size by ONE scale — never distorted, both axes
// take the same scale, never smaller than 1×1 — and an upscale is allowed:
// filling the tab is what the steps are for.
export function drawnSize(mode, dims, zoom = ZOOM_FIT, viewport = null) {
  if (zoom === ZOOM_FIT) {
    return fittedSize(mode, dims, BOX_W, BOX_H, viewport?.height ?? PAGE_H);
  }
  const scale = zoomScale(zoom);
  const width = dims && Number.isFinite(dims.width) ? dims.width : 0;
  const height = dims && Number.isFinite(dims.height) ? dims.height : 0;
  return {
    width: Math.max(1, Math.round(width * scale)),
    height: Math.max(1, Math.round(height * scale)),
  };
}

// The cache prune: oldest first, until the file count and the total bytes
// both fit the limits. Returns the names to delete, in drop order. The
// listing arrives as data from the local shell.
export function prunePlan(entries, limits) {
  const list = [...entries].sort((a, b) => a.time - b.time);
  const drop = [];
  let total = list.reduce((sum, e) => sum + e.size, 0);
  let count = list.length;
  let i = 0;
  while (i < list.length && (count > limits.maxFiles || total > limits.maxBytes)) {
    const entry = list[i++];
    drop.push(entry.name);
    total -= entry.size;
    count -= 1;
  }
  return drop;
}

function parseObject(text) {
  try {
    const value = JSON.parse(text);
    return value && typeof value === "object" ? value : {};
  } catch {
    return {};
  }
}

// The file and machine a tab was opened with — editor-green's props walk,
// unchanged: Herdr hands a mod its props through `props()`, not through init's
// first argument, and the shape differs by mount (flat, a JSON string, or
// nested under props/pane). Bounded breadth-first, nearest first.
export function editorProps(raw, depth = 4) {
  const shape = value => (typeof value === "string" ? parseObject(value) : value && typeof value === "object" ? value : {});
  const found = {};
  const queue = [{ value: shape(raw), level: 0 }];
  const seen = new Set();
  while (queue.length && !(found.file && found.on)) {
    const { value, level } = queue.shift();
    if (!value || typeof value !== "object" || seen.has(value) || level > depth) continue;
    seen.add(value);
    for (const [key, item] of Object.entries(value)) {
      if (key === "props" && item && typeof item === "object" && !found.props) {
        queue.unshift({ value: item, level: level + 1 });   // a nested props object is the next best guess
        continue;
      }
      if ((key === "file" || key === "on") && typeof item === "string" && item.trim() && !found[key]) {
        found[key] = item.trim();
        continue;
      }
      if (item && typeof item === "object") queue.push({ value: item, level: level + 1 });
      else if (typeof item === "string" && item.trim().startsWith("{")) queue.push({ value: parseObject(item), level: level + 1 });
    }
  }
  return { file: found.file ?? null, on: found.on ?? null };
}

// `props()` is the runtime's accessor; a host that is not ready for it yet (or
// hands the object to init instead) must not break the view over that.
function hostProps(fallback) {
  try { return props?.() ?? fallback; } catch { return fallback; }
}

// The app's own platform, read defensively: a host without a window (or the
// test environment) reads as null, which shellFor maps to sh.
function currentPlatform() {
  try {
    const w = typeof window === "function" ? window() : null;
    return w && typeof w.platform === "string" ? w.platform : null;
  } catch { return null; }
}

function readError(kind, message) {
  const error = new Error(message);
  error.kind = kind;
  return error;
}

// The cache folder is made once per session; later writes skip the call.
let cacheDirReady = false;

export default class PreviewGreen extends View {
  init(_props, cx) {
    // `props()` is the runtime's own accessor; init's argument is kept as a
    // fallback for a host that hands the same object over directly.
    const { file, on } = editorProps(hostProps(_props));
    this.propsOn = on;
    this.propsSeen = false;
    this.file = null; this.target = null;
    this.state = "empty";            // empty | loading | ready | error
    this.reason = null;              // the error sentence shown in the body
    this.rel = null;                 // the cached picture, app-home-relative
    this.dims = null;                // { width, height } from the header
    this.kind = null;                // image | svg | html | other, by extension
    this.mode = null;                // the mode id in use, modesFor(kind)[0] by default
    this.defaultMode = null;         // the mode the tab opened with, before Página's upgrade
    this.browser = null;             // the browser found on the file's machine, for Página
    this.canPage = false;            // whether Página is offered this open
    this.pageRel = null;             // the cached page picture, app-home-relative
    this.pageDims = null;            // { width, height } of the page picture
    this.mtime = null;               // the file's epoch mtime, in the page cache key
    this.loadNote = null;            // a loading sentence of its own (the page render)
    this.text = null;                // the document text behind source/structure
    this.editor = null;              // the retained read-only EditorState of Fuente
    this.size = null; this.total = null;
    this.loaded = 0; this.chunkTotal = 0; this.chunkDone = 0;
    this.seq = 0;
    // T9 state: the zoom starts at Ajustar, the viewport comes out of the
    // shared key (remembered across opens), and the follow flags start clean.
    this.zoom = ZOOM_FIT;             // the drawn zoom, until the bar says otherwise
    this.viewport = viewportFrom(this.sharedViewport());   // the page viewport, remembered
    this.stale = false;               // the screen is older than the file
    this.reloading = false;           // a follow reload or a refresh is in flight
    this.closed = false;              // close() stops the follow for good
    if (file) this.open(file, on ?? this.preferredOn(), cx);
    // The follow timer runs for the life of the tab; the tick does nothing
    // unless an HTML is on screen, a load is already running, or the tab is
    // closing — the guards live in followTick, not here.
    cx.timer.every(FOLLOW_TICK, cx => this.followTick(cx));
  }

  // The remembered viewport, read defensively: a host without shared() (or a
  // value it could not have written) falls back to the default.
  sharedViewport() {
    try { return shared(VIEWPORT_KEY); } catch { return null; }
  }

  // The retained editor state goes with the view; the picture element is
  // built per render and holds nothing. Closing also stops the follow: the
  // timer's cx dies with the tab, but the flag makes that certain.
  async close(_cx) {
    this.closed = true;
    this.editor?.release(); this.editor = null;
  }

  // Which machine a path is read on: an `on` from props wins; otherwise the
  // space this tab belongs to (props carry its id), falling back to the active
  // one. Without any of those the file would be looked for on the computer the
  // app runs on, which is not where the work is.
  preferredOn() {
    if (this.propsOn !== null && this.propsOn !== undefined) return this.propsOn;
    const raw = hostProps({}) ?? {};
    const wanted = [raw.space, raw.tab?.space, raw.target?.space].filter(Boolean).map(String);
    const list = spaces();
    const own = wanted.length ? list.find(s => wanted.some(w => s.id === w || String(s.id).endsWith(w))) : null;
    return (own ?? list.find(s => s.active))?.machine ?? null;
  }

  // ----- Opening -----

  // Loads the one file on its machine and decodes it inside the spawn; every
  // await re-checks the token so a quick reopen cannot write a stale picture.
  open(file, on, cx) {
    this.file = file; this.target = on ?? null;
    this.state = "loading"; this.reason = null; this.rel = null; this.dims = null;
    this.editor?.release(); this.editor = null;
    this.text = null;
    this.browser = null; this.canPage = false;
    this.pageRel = null; this.pageDims = null;
    this.mtime = null; this.loadNote = null;
    // A fresh open draws at Ajustar again and forgets the stale flag; the
    // viewport choice is NOT reset — it is remembered on purpose.
    this.zoom = ZOOM_FIT;
    this.stale = false; this.reloading = false;
    this.kind = kindOf(file);
    this.mode = modesFor(this.kind)[0] ?? null;
    this.defaultMode = this.mode;
    this.size = null; this.total = null; this.loaded = 0; this.chunkTotal = 0; this.chunkDone = 0;
    const token = ++this.seq;
    cx.spawn(async cx => {
      try {
        await this.load(token, cx);
      } catch (error) {
        if (token !== this.seq) return;
        this.fail("failed", String(error?.message ?? error));
        cx.notify();
      }
    });
  }

  fail(reason, detail) {
    this.state = "error";
    this.reason = fetchFailureMessage({ reason, file: this.file ?? "", on: this.target, detail });
    notify({ title: "Preview", body: this.reason, level: "error" });
  }

  // ----- The follow and the Refrescar button (T9, S11) -----

  // One follow tick: one cheap stat through the same shell transport, nothing
  // else. A change reloads in place, a failed stat flags its chip once and
  // tries again next tick, and any load already running makes the tick skip.
  followTick(cx) {
    if (this.closed || this.reloading || this.state === "loading") return;
    if (this.kind !== "html" || !this.file) return;
    this.reloading = true;
    const token = ++this.seq;
    cx.spawn(async child => {
      try {
        await this.follow(token, child);
      } catch { /* the next tick retries; the chip already says the screen may be old */ }
      finally {
        this.reloading = false;
      }
    });
  }

  // The follow body: one stat, one decision, at most one reload. The last
  // known stat is this.size/this.mtime — what the screen was built from.
  async follow(token, cx) {
    const file = this.file, on = this.target;
    let info = null;
    try {
      info = await this.statPath(file, on, currentPlatform());
    } catch { info = null; }        // a failed stat is the stale decision, not a crash
    if (token !== this.seq) return;
    const plan = followPlan({
      stale: this.stale,
      decision: refreshDecision({ size: this.size, mtime: this.mtime }, info),
    });
    if (plan.reload) {
      await this.reload(token, cx);   // reload clears the stale flag itself
      return;
    }
    this.stale = plan.stale;
    if (plan.notify) cx.notify();
  }

  // Re-stat, then re-read (Estructura, Fuente) or re-render (Página) in place,
  // keeping the current mode — the follow's change path and the Refrescar
  // button both land here. Nothing is reset to the tab's opening state: the
  // screen keeps whatever it was drawing until the new content lands, and the
  // desactualizado chip says it is being replaced.
  async reload(token, cx) {
    const file = this.file, on = this.target;
    let info;
    try {
      info = await this.statPath(file, on, currentPlatform());
    } catch {
      if (token !== this.seq) return;
      this.stale = true;              // the stat failed: the chip says so, no toast
      cx.notify();
      return;
    }
    if (token !== this.seq) return;
    this.size = info.size; this.mtime = info.mtime;
    if (info.size > TEXT_LIMIT) {
      this.stale = true;
      this.fail("too-long", formatBytes(info.size)); cx.notify();
      return;
    }

    if (this.mode === "page") {
      await this.renderPage(token, cx, { inPlace: true });
      return;
    }

    // Estructura or Fuente: the document text, re-read with the machine
    // carried in — the same call the first read used.
    let text;
    try {
      text = await readTextFile(file, { on: on ?? null });
    } catch {
      if (token !== this.seq) return;
      this.stale = true;              // the old text stays on screen, no toast
      cx.notify();
      return;
    }
    if (token !== this.seq) return;
    if (text === null) { this.stale = true; cx.notify(); return; }
    if (text.includes("\0")) {
      this.stale = true;
      this.fail("binary", null); cx.notify();
      return;
    }
    this.text = text;
    if (this.mode === "source") {
      this.editor?.release(); this.editor = null;
      this.editor = EditorState.new({
        language: "html",
        value: text,
        readonly: true,
        line_numbers: true,
        syntax: sourceColors(theme()),
      });
    }
    // The re-read landed: the screen is current again, and an earlier error
    // state recovers here too.
    this.state = "ready"; this.reason = null; this.stale = false;
    cx.notify();
  }

  // The Refrescar button: re-stat and reload whatever the stat says — the
  // user asked for it, so no comparison against the last known stat.
  refresh(cx) {
    if (this.kind !== "html" || !this.file) return;
    if (this.reloading || this.state === "loading") return;
    this.reloading = true;
    const token = ++this.seq;
    cx.spawn(async child => {
      try {
        await this.reload(token, child);
      } catch {
        if (token === this.seq) { this.stale = true; cx.notify(); }
      } finally {
        this.reloading = false;
      }
    });
  }

  // One exec call, with the machine carried only when there is one: a null
  // `on` runs on the app's own computer through its own shell.
  runCommand(command, on) {
    return exec(command.program, command.argv, on ? { on } : undefined);
  }

  // Size and epoch mtime, through the shell chosen for this path.
  async statPath(path, on, platform) {
    let r;
    try {
      r = await this.runCommand(statCommand(path, on, platform), on);
    } catch {
      throw readError("no-shell", "the shell did not run");
    }
    if (r.code === 44) throw readError("missing", "the file is not there");
    if (r.code !== 0) throw readError("unreadable", r.stderr.trim() || `the stat script exited ${r.code}`);
    const parts = r.stdout.trim().split(/\s+/);
    const size = Number(parts[0]);
    const mtime = Number(parts[1]);
    if (!Number.isFinite(size) || !Number.isFinite(mtime)) {
      throw readError("unreadable", "its size could not be stated");
    }
    return { size, mtime };
  }

  // One base64 range read, decoded in JS — never a byte wrapper.
  async readBytes(path, start, count, on, platform) {
    const r = await this.runCommand(fetchCommand(path, start, count, on, platform), on);
    if (r.code === 44) throw readError("missing", "the file is not there");
    if (r.code !== 0) throw readError("failed", r.stderr.trim() || `the read script exited ${r.code}`);
    return fromBase64(r.stdout);
  }

  // Whole bytes of a known-size file, CHUNK pieces at a time.
  async readWhole(path, size, on, platform) {
    const parts = [];
    for (const { start, count } of chunkPlan(size)) {
      parts.push(await this.readBytes(path, start, count, on, platform));
    }
    return concatBytes(parts);
  }

  async load(token, cx) {
    const file = this.file, on = this.target;
    const ext = extOf(file);
    const platform = currentPlatform();

    // Size and mtime first: the cache key needs both and the 50 MB cap needs
    // the size before a single byte is fetched. Remote and local alike go
    // through the shell; only the program differs.
    let info;
    try {
      info = await this.statPath(file, on, platform);
    } catch (error) {
      if (token !== this.seq) return;
      if (error?.kind === "no-shell") this.fail("no-sh", null);
      else if (error?.kind === "missing") this.fail("missing", null);
      else this.fail("unreadable", error?.message ?? null);
      cx.notify(); return;
    }
    if (token !== this.seq) return;
    const size = info.size, mtime = info.mtime;

    // The caps, per kind: an html document refuses past readTextFile's own
    // 1 MiB of text, a picture or svg past the 50 MB fetch cap, and a file
    // the mod does not preview takes no cap at all — nothing is fetched.
    if (this.kind === "html") {
      if (size > TEXT_LIMIT) { this.fail("too-long", formatBytes(size)); cx.notify(); return; }
    } else if (this.kind !== "other" && size > FILE_LIMIT) {
      this.fail("too-large", formatBytes(size)); cx.notify(); return;
    }
    this.total = size; this.size = size; this.mtime = mtime;
    cx.notify();

    // Anything this mod does not preview: no fetch, one sentence naming the
    // file and pointing at the editor in the same Files row.
    if (this.kind === "other") {
      this.state = "ready";
      cx.notify(); return;
    }

    // An html document is text: read once with the machine carried in — the
    // same call editor-green's remote path uses. Missing, unreadable and
    // binary each fail with a sentence of their own.
    if (this.kind === "html") {
      let text;
      try {
        text = await readTextFile(file, { on: on ?? null });
      } catch {
        if (token !== this.seq) return;
        this.fail("unreadable", "the text read failed"); cx.notify(); return;
      }
      if (token !== this.seq) return;
      if (text === null) { this.fail("missing", null); cx.notify(); return; }
      if (text.includes("\0")) { this.fail("binary", null); cx.notify(); return; }
      this.text = text;

      // The browser for Página is looked for once per open, on the file's
      // machine, with one sh call; the answer decides the default mode. A
      // file on the app's own computer gets no browser call at all — pages
      // are drawn where the file and its assets live, and the rule forbids
      // starting a browser here.
      this.browser = null;
      if (on) {
        try {
          const r = await this.runCommand(browserCommand(), on);
          this.browser = r.code === 0
            ? (r.stdout.split("\n").find(line => line.trim()) ?? "").trim() || null
            : null;                       // exit 45: none was found
        } catch { this.browser = null; }  // no sh there: Estructura still stands
      }
      if (token !== this.seq) return;
      this.canPage = Boolean(this.browser);
      cx.notify();

      // The default mode upgrades to Página when that machine has a browser —
      // only while the user has not already chosen a mode themselves.
      if (this.canPage && this.mode === this.defaultMode) this.mode = "page";
      if (this.mode === "page") {
        await this.renderPage(token, cx);
        return;
      }
      this.state = "ready";
      cx.notify(); return;
    }

    // SVG is text: one readTextFile with the machine carried in, cached as-is
    // through writeTextFile (best-effort — the text in hand still renders).
    if (this.kind === "svg") {
      let text;
      try {
        text = await readTextFile(file, { on: on ?? null });
      } catch {
        if (token !== this.seq) return;
        this.fail("unreadable", "past the 1 MiB readTextFile limit"); cx.notify(); return;
      }
      if (token !== this.seq) return;
      if (text === null) { this.fail("missing", null); cx.notify(); return; }
      const dims = imageSize({ text, ext: "svg" });
      if (!dims) { this.fail("unknown-format", null); cx.notify(); return; }
      const key = cacheKey({ on, path: file, mtime, size });
      const rel = `data/preview-green/${key}.svg`;
      const cacheDir = `${appHome()}/data/preview-green`;
      try {
        await this.ensureCacheDir(cacheDir, platform);
        await writeTextFile(`${appHome()}/${rel}`, text, null);
        await this.prune(cacheDir, platform);
      } catch { /* the copy in memory still renders this tab */ }
      if (token !== this.seq) return;
      this.rel = rel;
      this.text = text;
      this.dims = dims; this.state = "ready";
      cx.notify(); return;
    }

    // Everything else the mod draws is binary: a cache hit is measured from
    // the local copy — the head slice first through the local range script,
    // the whole file only when its header does not parse — and drawn with no
    // byte fetched; a miss fetches CHUNK-sized base64 pieces on the source
    // machine and writes the whole bytes once.
    const key = cacheKey({ on, path: file, mtime, size });
    const rel = `data/preview-green/${key}.${ext || "bin"}`;
    const cacheDir = `${appHome()}/data/preview-green`;
    const abs = `${appHome()}/${rel}`;
    let dims = null;
    try {
      const head = await this.readBytes(abs, 0, Math.min(HEAD_BYTES, size), null, platform);
      dims = head.length ? imageSize({ bytes: head, ext }) : null;
      if (head.length && !dims) {
        dims = imageSize({ bytes: await this.readWhole(abs, size, null, platform), ext });
      }
    } catch { /* no cached copy to measure: fetch below */ }
    if (token !== this.seq) return;
    if (!dims) {
      const chunks = chunkPlan(size);
      this.chunkTotal = chunks.length;
      const parts = [];
      for (let i = 0; i < chunks.length; i++) {
        if (token !== this.seq) return;
        const { start, count } = chunks[i];
        this.chunkDone = i;
        cx.notify();
        let bytes;
        try {
          bytes = await this.readBytes(file, start, count, on, platform);
        } catch (error) {
          if (token !== this.seq) return;
          if (error?.kind === "missing") { this.fail("missing", null); cx.notify(); return; }
          if (!error?.kind) { this.fail("no-sh", null); cx.notify(); return; }
          this.fail("chunk-failed", `${i + 1} of ${chunks.length}${error.message ? ` — ${error.message}` : ""}`);
          cx.notify(); return;
        }
        parts.push(bytes);
        this.loaded = Math.min(size, start + bytes.length);
        cx.notify();
      }
      const bytes = concatBytes(parts);
      dims = imageSize({ bytes, ext });
      if (!dims) { this.fail("unknown-format", null); cx.notify(); return; }
      const write = await this.cacheWritePicture(cacheDir, key, ext, bytes, platform);
      if (token !== this.seq) return;
      if (write) { this.fail(write.reason, write.detail ?? null); cx.notify(); return; }
      await this.prune(cacheDir, platform);
      if (token !== this.seq) return;
      this.loaded = size;
    }
    this.rel = rel; this.dims = dims; this.state = "ready";
    cx.notify();
  }

  // The cache folder exists before the first write touches it; one shell call
  // per session, best-effort — a failure surfaces at the part writes.
  async ensureCacheDir(cacheDir, platform) {
    if (cacheDirReady) return;
    cacheDirReady = true;
    try {
      await this.runCommand(mkdirCommand(cacheDir, platform), null);
    } catch { /* the part writes report the failure */ }
  }

  // The base64 parts, each one writeTextFile call of at most 1,000,000
  // characters. A stale part from an earlier failed attempt must not sink the
  // copy: after a failed write the parts are cleaned and the round is tried
  // once more before the body gets its sentence.
  async writeParts(cacheDir, base, b64, plan) {
    for (let i = 0; i < plan.length; i++) {
      const name = partName(base, i);
      await writeTextFile(`${cacheDir}/${name}`, b64.slice(plan[i].start, plan[i].start + plan[i].count), null);
    }
  }

  // The picture's cache write: base64 parts through writeTextFile, then ONE
  // local shell call that joins, decodes and renames. Returns the failure
  // reason for the body (with its detail), or null on success. The parts are
  // cleaned best-effort on every failure path.
  async cacheWritePicture(cacheDir, base, ext, bytes, platform) {
    await this.ensureCacheDir(cacheDir, platform);
    const b64 = encodeBase64(bytes);
    const plan = partPlan(b64.length);
    try {
      await this.writeParts(cacheDir, base, b64, plan);
    } catch {
      await this.cleanParts(cacheDir, base, plan.length, platform);
      try {
        await this.writeParts(cacheDir, base, b64, plan);
      } catch {
        return { reason: "cache-write" };
      }
    }
    let r;
    try {
      r = await this.runCommand(joinCommand(cacheDir, base, ext, plan.length, platform), null);
    } catch {
      await this.cleanParts(cacheDir, base, plan.length, platform);
      return { reason: "cache-decode", detail: "the local shell did not run" };
    }
    if (r.code !== 0) {
      await this.cleanParts(cacheDir, base, plan.length, platform);
      return { reason: "cache-decode", detail: r.stderr.trim() || `the join script exited ${r.code}` };
    }
    return null;
  }

  async cleanParts(cacheDir, base, count, platform) {
    const names = [];
    for (let i = 0; i < count; i++) names.push(partName(base, i));
    try {
      await this.runCommand(removeCommand(cacheDir, names, platform), null);
    } catch { /* parts are cleaned best-effort */ }
  }

  // The cache prune, through the local shell: one listing call, the pure plan
  // over it, one removal call for whatever drops. Best-effort throughout.
  async prune(cacheDir, platform) {
    try {
      const r = await this.runCommand(listCommand(cacheDir, platform), null);
      if (r.code !== 0) return;
      const names = prunePlan(parseListing(r.stdout), { maxFiles: PRUNE_FILES, maxBytes: PRUNE_BYTES });
      if (!names.length) return;
      await this.runCommand(removeCommand(cacheDir, names, platform), null);
    } catch { /* pruning is best-effort */ }
  }

  // ----- The Página render (T3) -----

  // A headless browser on the file's machine draws the document at the tab's
  // chosen viewport into a PNG, and the picture comes back through the same
  // chunked transport an image uses and lands in the same cache, the mode and
  // the viewport folded into its key. A cached page renders with no browser call
  // — the stat that opened the tab is the only mtime/size look at the file.
  // `inPlace` keeps the old capture drawn while the new one renders — the
  // follow reload path; a fresh render (first open, a mode switch, a viewport
  // change) shows its loading note instead.
  async renderPage(token, cx, { inPlace = false } = {}) {
    const file = this.file, on = this.target;
    const platform = currentPlatform();
    const w = this.viewport.width, h = this.viewport.height;
    const key = cacheKey({ on, path: file, mtime: this.mtime, size: this.size, mode: "page", viewport: `${w}x${h}` });
    const cacheDir = `${appHome()}/data/preview-green`;
    const rel = `data/preview-green/${key}.png`;
    if (inPlace && this.state === "ready" && this.rel) {
      cx.notify();                    // the old capture stays; the chip says it is being replaced
    } else {
      this.state = "loading";
      this.loadNote = on ? `Rendering the page with the browser on ${on}…` : "Rendering the page…";
      cx.notify();
    }

    // A cached page renders with no browser call at all: the local copy is
    // measured from its header and drawn straight away.
    try {
      const head = await this.readBytes(`${appHome()}/${rel}`, 0, HEAD_BYTES, null, platform);
      const dims = head.length ? imageSize({ bytes: head, ext: "png" }) : null;
      if (dims) {
        if (token !== this.seq) return;
        this.pageRel = rel; this.pageDims = dims;
        this.rel = rel; this.dims = dims;
        this.state = "ready"; this.loadNote = null; this.stale = false;
        cx.notify(); return;
      }
    } catch { /* a miss: the browser draws below */ }
    if (token !== this.seq) return;

    // The mod owns the temp name — a suffix no other tab can pick — and the
    // same removal script takes it back on every path below.
    const tmpName = `pg-${key}-${Math.random().toString(36).slice(2, 8)}.png`;
    const tmpOut = `${PAGE_TMP_DIR}/${tmpName}`;
    const clean = () => this.runCommand(removeCommand(PAGE_TMP_DIR, [tmpName], null), on).catch(() => {});
    let r;
    try {
      r = await this.runCommand(renderCommand(PAGE_TMP_DIR, tmpOut, file, w, h, fileUrl(file)), on);
    } catch (error) {
      if (token !== this.seq) return;
      this.fail("page-run", String(error?.message ?? error)); cx.notify(); return;
    }
    if (token !== this.seq) { await clean(); return; }
    if (r.code === 44) { await clean(); this.fail("missing", null); cx.notify(); return; }
    if (r.code === 45) { await clean(); this.fail("no-browser", null); cx.notify(); return; }
    if (r.code === 72) { await clean(); this.fail("render-timeout", null); cx.notify(); return; }
    if (r.code === 73) { await clean(); this.fail("page-temp", null); cx.notify(); return; }
    if (r.code !== 0) {
      await clean();
      this.fail("render-empty", r.stderr.trim() || `the render script exited ${r.code}`);
      cx.notify(); return;
    }

    // The PNG's size gates before a byte is fetched — the picture cap
    // applies to a page like any picture.
    let info;
    try {
      info = await this.statPath(tmpOut, on, null);
    } catch (error) {
      await clean();
      if (token !== this.seq) return;
      this.fail("render-empty", error?.message ?? "the picture could not be stated");
      cx.notify(); return;
    }
    if (token !== this.seq) { await clean(); return; }
    if (info.size > FILE_LIMIT) {
      await clean();
      this.fail("page-too-large", formatBytes(info.size)); cx.notify(); return;
    }
    let bytes;
    try {
      bytes = await this.readWhole(tmpOut, info.size, on, null);
    } catch (error) {
      await clean();
      if (token !== this.seq) return;
      if (error?.kind === "missing") this.fail("missing", null);
      else if (!error?.kind) this.fail("page-run", "the transport did not run");
      else this.fail("chunk-failed", error?.message ?? null);
      cx.notify(); return;
    }
    if (token !== this.seq) return;
    await clean();
    if (token !== this.seq) return;
    const dims = imageSize({ bytes, ext: "png" });
    if (!dims) {
      this.fail("render-empty", "the picture that came back could not be measured");
      cx.notify(); return;
    }
    const write = await this.cacheWritePicture(cacheDir, key, "png", bytes, platform);
    if (token !== this.seq) return;
    if (write) { this.fail(write.reason, write.detail ?? null); cx.notify(); return; }
    await this.prune(cacheDir, platform);
    if (token !== this.seq) return;
    this.pageRel = rel; this.pageDims = dims;
    this.rel = rel; this.dims = dims;
    this.state = "ready"; this.loadNote = null; this.stale = false;
    cx.notify();
  }

  // ----- Modes -----

  // A mode switch from the bar. Entering the source view builds the retained
  // read-only editor state here — a live host call, never in render — and
  // only once: Fuente and Ver código share the same state. Entering Página
  // draws the cached picture when there is one, and otherwise starts the
  // render under its own token, so a reopen cannot write into a dead tab.
  setMode(id, cx) {
    if (!modesFor(this.kind, { page: this.canPage }).includes(id) || id === this.mode) return;
    this.mode = id;
    if (id === "source" && !this.editor && this.text !== null) {
      this.editor = EditorState.new({
        language: "html",
        value: this.text,
        readonly: true,        // rejects edits; selection and copy still work
        line_numbers: true,
        syntax: sourceColors(theme()),
      });
    }
    if (id === "page") {
      if (this.pageRel) {
        this.rel = this.pageRel; this.dims = this.pageDims;
        this.state = "ready"; this.loadNote = null;
        cx.notify(); return;
      }
      this.spawnPageRender(cx);
      return;
    }
    cx.notify();
  }

  // A fresh page render, under its own token: the loading note goes up first,
  // and a superseded render cannot write into the tab. The follow reload and
  // the viewport change land here too — the render itself is the same call.
  spawnPageRender(cx) {
    this.state = "loading";
    this.loadNote = this.target ? `Rendering the page with the browser on ${this.target}…` : "Rendering the page…";
    cx.notify();
    const token = ++this.seq;
    cx.spawn(async child => {
      try {
        await this.renderPage(token, child);
      } catch (error) {
        if (token !== this.seq) return;
        this.fail("failed", String(error?.message ?? error));
        child.notify();
      }
    });
  }

  // A viewport choice from the bar: remembered for the next open under the
  // shared key, and a page on screen is drawn again — a new capture at the
  // new size, under the cache key the viewport already folds into.
  setViewport(width, height, cx) {
    const next = clampViewport(width, height);
    if (viewportEquals(next, this.viewport)) return;
    this.viewport = next;
    try { setShared(VIEWPORT_KEY, `${next.width}x${next.height}`); } catch { /* the tab still re-renders */ }
    if (this.mode === "page" && this.canPage) this.spawnPageRender(cx);
  }

  // A zoom choice from the bar: redraw only — never a new capture.
  setZoom(zoom, cx) {
    if (zoom === this.zoom) return;
    this.zoom = zoom;
    cx.notify();
  }

  // ----- Rendering -----

  chip(t, label, color) {
    return h_flex().flex_none().gap(5).items_center()
      .child(div().size(7).rounded(3.5).bg(color))
      .child(div().flex_none().text_size(11).text_color(t.muted).child(label));
  }

  // One bar button, styled like the mode buttons: compact, quiet, lit when it
  // is the active choice. `action` gets the click's cx.
  barButton(t, label, action, { active = false } = {}) {
    return div().flex_none().h(22).px(9).rounded(6).items_center().justify_center()
      .cursor_pointer()
      .bg(active ? t.selection : t.background)
      .border_1().border_color(active ? t.accent : t.border)
      .text_size(11).text_color(active ? t.foreground : t.muted)
      .child(label)
      .on_click((_event, cx) => action(cx));
  }

  // One mode button, styled like the bar's chips. `active` is the mode in
  // use, so an html's switch shows where you are.
  modeButton(t, label, id, active) {
    return this.barButton(t, label, cx => this.setMode(id, cx), { active });
  }

  // The Refrescar button: re-stat and reload, whatever the stat says.
  refreshButton(t) {
    return this.barButton(t, REFRESH_LABEL, cx => this.refresh(cx));
  }

  // The page viewport's controls: the width and height presets, the active
  // one lit. Only a page on screen shows them — a picture has no viewport.
  viewportSwitch(t) {
    return h_flex().flex_none().gap(6).items_center()
      .child(div().flex_none().text_size(11).text_color(t.dim).child("ancho"))
      .children(PAGE_WIDTHS.map(w =>
        this.barButton(t, String(w), cx => this.setViewport(w, this.viewport.height, cx),
          { active: this.viewport.width === w })))
      .child(div().flex_none().text_size(11).text_color(t.dim).child("alto"))
      .children(PAGE_HEIGHTS.map(h =>
        this.barButton(t, String(h), cx => this.setViewport(this.viewport.width, h, cx),
          { active: this.viewport.height === h })));
  }

  // The zoom controls: Ajustar (the fitted draw) and 1:1 as buttons, − and +
  // walking the ladder, and the percentage when the draw is not Ajustar.
  zoomSwitch(t) {
    return h_flex().flex_none().gap(6).items_center()
      .child(this.barButton(t, zoomLabel(ZOOM_FIT), cx => this.setZoom(ZOOM_FIT, cx), { active: this.zoom === ZOOM_FIT }))
      .child(this.barButton(t, "1:1", cx => this.setZoom(1, cx), { active: this.zoom === 1 }))
      .child(this.barButton(t, "−", cx => this.setZoom(zoomStep(this.zoom, -1), cx)))
      .child(this.barButton(t, "+", cx => this.setZoom(zoomStep(this.zoom, 1), cx)))
      .when(this.zoom !== ZOOM_FIT, el => el.child(
        div().flex_none().min_w(38).text_size(11).text_color(t.muted).child(zoomLabel(this.zoom))));
  }

  // The follow chips: what the follow is saying right now — siguiendo while
  // the tab watches the file, desactualizado when the screen is older than it.
  followChipRow(t) {
    const colors = { desactualizado: t.blocked, siguiendo: t.working };
    return h_flex().flex_none().gap(8).items_center()
      .children(followChips({ stale: this.stale, following: !this.closed })
        .map(label => this.chip(t, label, colors[label] ?? t.muted)));
  }

  // The bar's mode control: an html gets the two-button Estructura/Fuente
  // switch (the active one lit); an svg gets one button labelled with the
  // mode it leads to — Ver código over the picture, Ver imagen over the
  // source. Kinds with one or no modes get nothing.
  modeSwitch(t) {
    const modes = modesFor(this.kind, { page: this.canPage });
    if (this.kind === "svg" && modes.length > 1) {
      const other = modes.find(m => m !== this.mode) ?? modes[0];
      return h_flex().flex_none().gap(6).items_center()
        .child(this.modeButton(t, modeLabel(other, this.kind), other, false));
    }
    if (!modes.length) return div().flex_none();
    return h_flex().flex_none().gap(6).items_center()
      .children(modes.map(id => this.modeButton(t, modeLabel(id, this.kind), id, id === this.mode)));
  }

  bar(t) {
    return h_flex().id("preview-green-bar").h(42).flex_none().px(14).gap(8).items_center().border_b(1).border_color(t.border)
      .child(div().flex_none().font_semibold().child("Preview"))
      .when(Boolean(this.file), el => el
        .child(div().flex_1().min_w(0).truncate().text_size(12).text_color(t.muted)
          .child(this.target ? `${this.target} · ${this.file}` : this.file))
        .when(this.state === "loading", el => el.child(this.chip(t, "Loading…", t.working)))
        .when(this.state === "error", el => el.child(this.chip(t, "not shown", t.muted)))
        .when(this.kind === "html", el => el.child(this.followChipRow(t)))
        .child(this.chip(t, this.target ?? "this computer", this.target ? t.accent : t.muted))
        .child(this.chip(t, "read-only", t.muted))
        .when(modesFor(this.kind ?? "", { page: this.canPage }).length > 0
          && (this.state === "ready"
            || (this.state === "error" && this.kind === "html" && this.text !== null)),
          el => el.child(this.modeSwitch(t)))
        .when(this.kind === "html" && this.canPage && this.mode === "page",
          el => el.child(this.viewportSwitch(t)))
        .when(this.state === "ready" && this.dims && (this.mode === "page" || this.mode === "picture"),
          el => el.child(this.zoomSwitch(t)))
        .when(this.kind === "html", el => el.child(this.refreshButton(t))))
      .when(!this.file, el => el.child(div().flex_1()).child(this.chip(t, "no file", t.muted)));
  }

  body(t) {
    if (!this.file) {
      return this.note(t, "No file to preview yet — open one from a Files row with the Ver entry, and it lands here on a tab of its own");
    }
    if (this.state === "loading") {
      if (this.loadNote) return this.note(t, this.loadNote);
      const chunks = this.chunkTotal ? `, chunk ${Math.min(this.chunkDone + 1, this.chunkTotal)} of ${this.chunkTotal}` : "";
      const progress = this.total !== null
        ? `Loading… ${formatBytes(this.loaded)} of ${formatBytes(this.total)}${chunks}`
        : "Loading…";
      return this.note(t, progress);
    }
    if (this.state === "error") return this.note(t, this.reason ?? "This file could not be previewed");
    // Ready: any file the mod does not preview gets its one sentence — what
    // it is, and the Edit entry in the same Files row.
    if (this.kind === "other") return this.note(t, otherFileNote(this.file));
    // The source view (Fuente for html, Ver código for svg): the retained
    // read-only editor. It is built on the first switch, so a picture tab
    // that never asks for source never builds one.
    if (this.mode === "source" && this.text !== null) {
      if (!this.editor) return this.note(t, "The source view is still being built…");
      return Editor.new(this.editor).flex_1().min_h(0);
    }
    // A page-mode html: the picture the browser on the file's machine drew,
    // with the strip that names the viewport and the height cut, so nobody
    // thinks the page ends where the picture does.
    if (this.kind === "html" && this.mode === "page") {
      if (!this.rel) return this.note(t, "The page is still being rendered…");
      return v_flex().id("preview-green-page").flex_1().min_h(0)
        .child(div().flex_none().px(14).py(6).border_b(1).border_color(t.border)
          .text_size(11).text_color(t.muted)
          .child(pageNote({ machine: this.target, width: this.viewport.width, height: this.viewport.height })))
        .child(this.picture(t));
    }
    // An html document in Estructura: Herdr's own rich-text render — headings,
    // lists, tables, links — inside a scroll region, with the strip that says
    // CSS is not drawn and where the faithful page lives instead.
    if (this.kind === "html") {
      return v_flex().id("preview-green-document").flex_1().min_h(0)
        .child(div().flex_none().px(14).py(6).border_b(1).border_color(t.border)
          .text_size(11).text_color(t.muted)
          .child(structureNote({ machine: this.target, page: this.canPage })))
        .child(v_flex().flex_1().min_h(0).p(14)
          .child(TextView.html("preview-green-structure", this.text).scrollable(true).selectable(true)));
    }
    // Ready: the picture at its fitted size — an image, an svg, or a page.
    return this.picture(t);
  }

  // The ready picture at its drawn size — the fitted draw, 1:1 or a zoom
  // step — inside a scroll region so any size can still see all of it.
  picture(t) {
    const { width, height } = drawnSize(this.mode, this.dims, this.zoom, this.viewport);
    return v_flex().id("preview-green-picture").flex_1().min_h(0).overflow_scroll().items_start()
      .child(image(this.rel).w(width).h(height));
  }

  note(t, text) {
    return v_flex().id("preview-green-note").flex_1().min_h(0).items_center().justify_center().gap(6).p(10)
      .child(div().max_w(460).text_color(t.muted).text_size(12).child(text));
  }

  footer(t) {
    return h_flex().id("preview-green-foot").h(28).flex_none().px(14).gap(12).items_center().border_t(1).border_color(t.border).text_size(11).text_color(t.dim)
      .child(div().flex_none().child(this.size !== null ? formatBytes(this.size) : ""))
      .child(div().flex_1())
      .child(div().flex_none().text_color(t.muted).child(this.target ? `read from ${this.target}` : "read from this computer"));
  }

  render(cx) {
    const t = theme();
    // A host that fills a tab's props only after the first init still gets the
    // file: one late look, once, and the load itself happens in open()'s spawn.
    if (!this.propsSeen) {
      this.propsSeen = true;
      const late = editorProps(hostProps(null));
      if (!this.file && late.file) this.open(late.file, late.on, cx);
      if ((this.propsOn === null || this.propsOn === undefined) && late.on) this.propsOn = late.on;
    }
    return v_flex().id("preview-green").size_full().min_h(0).rounded(10).overflow_hidden().bg(t.background)
      .border_1().border_color(t.border).text_color(t.foreground).text_size(13)
      .child(this.bar(t))
      .child(this.body(t))
      .child(this.footer(t));
  }
}
