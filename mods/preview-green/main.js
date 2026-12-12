// One file in its own tab — a picture, an HTML document or an SVG — drawn or
// rendered from bytes fetched off the machine the space lives on. Nothing here
// assumes the file is on the computer the app runs on: local files go through
// Node fs/promises (stat/readFile, no shell), remote ones through
// exec("sh", …, { on }) — the machine is chosen by the same ladder
// editor-green uses (an `on` in props wins, then the space this tab belongs
// to, then this computer). This is T2: image mode (T1) plus HTML and SVG text.
// An .html/.htm/.xhtml file opens as Estructura — Herdr's own TextView.html,
// the rich-text render (headings, lists, tables, links), with no CSS by
// design; the body says so in one line, and a CSS-faithful page stays T3, a
// headless browser on the remote, still pending. Estructura switches to
// Fuente, the same text with syntax colors, and an .svg — which still opens
// as a picture — carries a Ver código button to that same source view. Any
// other file gets one sentence naming what it is and pointing at Edit in the
// same Files row: this mod is not a generic viewer. The Ver entry in
// better-files ships with the installer and opens this tab (T4).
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
// -w0`, which BSD/macOS coreutils lack. The chunks are decoded with
// Buffer.from(text, "base64"), concatenated, and written once into the cache.
// The machine side needs `sh`; a host without it (Windows) answers with a
// rejection that the body spells out. SVG is text: readTextFile(path, { on })
// carries it whole, no chunking, and the text itself is cached.
//
// The cache lives in <appHome>/data/preview-green/, keyed by
// sha256(machine, path, mtime, size): an unchanged file is drawn from cache and
// not a byte is fetched again; a changed mtime re-fetches. It is `data/`, never
// `mods/`, because a write under mods/ reloads the mod. `image()` is handed the
// app-home-relative path; fs gets the absolute one. The cache is pruned to 200
// files / 500 MB, oldest first.
//
// `image()` fills the rect it is given and the mod API has no `object_fit`, so
// the natural size is parsed from the file header (PNG IHDR, GIF, a JPEG SOFn
// scan, WebP VP8/VP8L/VP8X, SVG width/height/viewBox) and the picture is
// scaled to fit a nominal 900×640 box, never upscaled past 1:1 — that is what
// keeps a 3000×2000 photo from distorting inside a 900×640 rect. A size that
// cannot be read is not drawn: stretching an unknown picture is worse than a
// sentence explaining why nothing is shown.
//
// Caps and failures each get their own sentence in the body, never an empty
// panel: 2 MB per chunk, 50 MB per file (refused with its size named), missing
// file (the script exits 44), a machine that cannot run the script, a failed
// chunk, and a header the parser cannot read. A Loading… state with the bytes
// fetched so far is expected while chunks arrive.
//
// Keys are not set by the mod (there is nothing to save); Herdr takes
// shortcuts from the app's keys.json only. The bar names the machine the read
// carries (or "this computer") beside Loading… and read-only chips; the footer
// shows the file's size and the machine.
import { View, div, image, TextView } from "gpui-kit";
import { v_flex, h_flex, Editor, EditorState } from "gpui-base";
import { props, appHome, exec, notify, readTextFile, spaces, theme } from "herdr";
import { stat, readFile, writeFile, mkdir, readdir, unlink, open } from "node:fs/promises";
import { createHash } from "node:crypto";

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

// The nominal box the picture is scaled into — roughly a tab's body. Fitting
// happens against this, never against a measured layout, because the mod API
// has no object_fit: the rect `image()` gets must already have the right shape.
export const BOX_W = 900;
export const BOX_H = 640;

// The cache holds at most this many files / bytes; older entries go first.
export const PRUNE_FILES = 200;
export const PRUNE_BYTES = 500 * 1024 * 1024;

// One chunk read, machine side: exit 44 names a missing file so the body can
// say so, `tail -c +$((start+1))` is 1-based, and `tr -d '\n'` flattens the
// base64 (base64 -w0 does not exist on BSD/macOS).
export const FETCH_SCRIPT = `p=$1; start=$2; count=$3
[ -e "$p" ] || exit 44
tail -c +$((start+1)) "$p" | head -c "$count" | base64 | tr -d '\\n'`;

// Size and mtime in one call, GNU stat first, BSD/macOS spelling second.
// mtime is epoch seconds — all the cache key needs to notice a change.
export const STAT_SCRIPT = `p=$1
[ -e "$p" ] || exit 44
stat -c "%s %Y" "$p" 2>/dev/null || stat -f "%z %m" "$p"`;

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
// draws; `html` is the two-mode document; everything else gets one sentence.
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
// opens in. `other` offers no mode at all: its body is one sentence.
export function modesFor(kind) {
  switch (kind) {
    case "image": return ["picture"];
    case "svg": return ["picture", "source"];
    case "html": return ["structure", "source"];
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

// The cache key: machine, path, mtime and size, joined with NUL so no field
// can bleed into the next. 32 hex characters keep cache file names short.
export function cacheKey({ on = null, path, mtime, size }) {
  return createHash("sha256").update([on ?? "", path, mtime, size].join("\0")).digest("hex").slice(0, 32);
}

// The chunk reads for a whole file: [start, count) slices of CHUNK bytes.
export function chunkPlan(size, chunk = CHUNK) {
  const out = [];
  for (let start = 0; start < size; start += chunk) out.push({ start, count: Math.min(chunk, size - start) });
  return out;
}

// The first 128 KiB of a cached picture: every header the size parser reads
// sits there (a JPEG's SOFn can sit behind a large EXIF block, which is why the
// caller falls back to a whole read when this slice does not parse). Without
// this, measuring a cached 40 MB picture would pull it into memory on every
// open, cache hit or not.
export const HEAD_BYTES = 128 * 1024;

async function headBytes(path) {
  const handle = await open(path, "r");
  try {
    const buffer = Buffer.alloc(HEAD_BYTES);
    const { bytesRead } = await handle.read(buffer, 0, HEAD_BYTES, 0);
    return buffer.subarray(0, bytesRead);
  } finally {
    await handle.close();
  }
}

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
// the sh stderr).
export function fetchFailureMessage({ reason, file = "", on = null, detail = null }) {
  const where = on ? ` on ${on}` : "";
  switch (reason) {
    case "missing": return `This file is not there${where}, so there is nothing to preview`;
    case "too-large": return `${file}${where} is ${detail}, past the ${formatBytes(FILE_LIMIT)} a preview fetches, so it is not shown`;
    case "too-long": return `${file}${where} is ${detail}, past the ${formatBytes(TEXT_LIMIT)} of text one read brings, so it is not shown`;
    case "binary": return `${file}${where} holds NUL bytes — it is binary, not text, so it is not shown`;
    case "no-sh": return `The machine ${on ?? "the remote"} could not run the read script — it may have no sh or be unreachable, so the preview is not shown`;
    case "unreadable": return `${file}${where} could not be read${detail ? ` (${detail})` : ""}, so it is not shown`;
    case "chunk-failed": return `Reading ${file}${where} failed at chunk ${detail}, so the preview is not shown`;
    case "unknown-format": return `The natural size of ${file} could not be read from its header, and drawing it would stretch it, so it is not shown`;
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

function pngSize(bytes) {
  if (bytes.length < 24) return null;
  if (bytes.toString("latin1", 12, 16) !== "IHDR") return null;
  return { width: bytes.readUInt32BE(16), height: bytes.readUInt32BE(20) };
}

function gifSize(bytes) {
  if (bytes.length < 10) return null;
  return { width: bytes.readUInt16LE(6), height: bytes.readUInt16LE(8) };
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
  if (bytes.length < 20 || bytes.toString("latin1", 0, 4) !== "RIFF" || bytes.toString("latin1", 8, 12) !== "WEBP") return null;
  let pos = 12;
  while (pos + 8 <= bytes.length) {
    const fourcc = bytes.toString("latin1", pos, pos + 4);
    const size = bytes.readUInt32LE(pos + 4);
    const data = pos + 8;
    if (fourcc === "VP8 ") {
      if (size < 10 || data + 10 > bytes.length) return null;
      return { width: bytes.readUInt16LE(data + 6) & 0x3fff, height: bytes.readUInt16LE(data + 8) & 0x3fff };
    }
    if (fourcc === "VP8L") {
      if (size < 5 || data + 5 > bytes.length || bytes[data] !== 0x2f) return null;
      const bits = bytes.readUInt32LE(data + 1);
      return { width: (bits & 0x3fff) + 1, height: ((bits >> 14) & 0x3fff) + 1 };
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
    if (!Buffer.isBuffer(bytes) || bytes.length < 8) return null;
    if (bytes[0] === 0x89 && bytes.toString("latin1", 1, 4) === "PNG") return pngSize(bytes);
    if (bytes.toString("latin1", 0, 4) === "GIF8") return gifSize(bytes);
    if (bytes[0] === 0xff && bytes[1] === 0xd8) return jpegSize(bytes);
    return webpSize(bytes);
  } catch {
    return null;
  }
}

// The scale that fits the picture into the nominal box, capped at 1:1 —
// never an upscale, never a distortion (both axes take the same scale).
export function fitScale(width, height, boxW = BOX_W, boxH = BOX_H) {
  if (!(width > 0 && height > 0)) return 0;
  return Math.min(boxW / width, boxH / height, 1);
}

// The cache prune: oldest first, until the file count and the total bytes
// both fit the limits. Returns the names to delete, in drop order.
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
    this.text = null;                // the document text behind source/structure
    this.editor = null;              // the retained read-only EditorState of Fuente
    this.size = null; this.total = null;
    this.loaded = 0; this.chunkTotal = 0; this.chunkDone = 0;
    this.seq = 0;
    if (file) this.open(file, on ?? this.preferredOn(), cx);
  }

  // The retained editor state goes with the view; the picture element is
  // built per render and holds nothing.
  async close(_cx) {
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
    this.kind = kindOf(file);
    this.mode = modesFor(this.kind)[0] ?? null;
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

  async load(token, cx) {
    const file = this.file, on = this.target;
    const ext = extOf(file);

    // Size and mtime first: the cache key needs both and the 50 MB cap needs
    // the size before a single byte is fetched.
    let size = 0, mtime = 0;
    if (on) {
      let r;
      try {
        r = await exec("sh", ["-c", STAT_SCRIPT, "preview-green", file], { on });
      } catch {
        if (token !== this.seq) return;
        this.fail("no-sh", null); cx.notify(); return;
      }
      if (token !== this.seq) return;
      if (r.code === 44) { this.fail("missing", null); cx.notify(); return; }
      if (r.code !== 0) { this.fail("unreadable", r.stderr.trim() || `sh exited ${r.code}`); cx.notify(); return; }
      const parts = r.stdout.trim().split(/\s+/);
      size = Number(parts[0]); mtime = Number(parts[1]);
      if (!Number.isFinite(size) || !Number.isFinite(mtime)) {
        this.fail("unreadable", "its size could not be stated"); cx.notify(); return;
      }
    } else {
      let info;
      try {
        info = await stat(file);
      } catch (error) {
        if (token !== this.seq) return;
        this.fail(error?.code === "ENOENT" ? "missing" : "unreadable", error?.code ?? null); cx.notify(); return;
      }
      if (token !== this.seq) return;
      size = info.size; mtime = info.mtimeMs;
    }
    // The caps, per kind: an html document refuses past readTextFile's own
    // 1 MiB of text, a picture or svg past the 50 MB fetch cap, and a file
    // the mod does not preview takes no cap at all — nothing is fetched.
    if (this.kind === "html") {
      if (size > TEXT_LIMIT) { this.fail("too-long", formatBytes(size)); cx.notify(); return; }
    } else if (this.kind !== "other" && size > FILE_LIMIT) {
      this.fail("too-large", formatBytes(size)); cx.notify(); return;
    }
    this.total = size; this.size = size;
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
      this.text = text; this.state = "ready";
      cx.notify(); return;
    }

    // SVG is text: one readTextFile with the machine carried in, cached as-is.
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
      await this.cacheWrite(`${key}.svg`, Buffer.from(text, "utf8"));
      if (token !== this.seq) return;
      this.rel = `data/preview-green/${key}.svg`;
      this.text = text;
      this.dims = dims; this.state = "ready";
      cx.notify(); return;
    }

    // Everything else the mod draws is binary: cache hit draws with no byte fetched, a miss
    // fetches CHUNK-sized base64 pieces and writes the whole bytes once.
    const key = cacheKey({ on, path: file, mtime, size });
    const rel = `data/preview-green/${key}.${ext || "bin"}`;
    let dims = null;
    const cached = `${appHome()}/${rel}`;
    try {
      if ((await stat(cached)).isFile()) {
        // The head slice first — cheap — and the whole file only when its
        // header does not parse, so an unchanged picture is never re-fetched.
        dims = imageSize({ bytes: await headBytes(cached), ext }) ?? imageSize({ bytes: await readFile(cached), ext });
      }
    } catch { /* no cached copy: fetch below */ }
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
        let r;
        try {
          r = await exec("sh", ["-c", FETCH_SCRIPT, "preview-green", file, String(start), String(count)], { on });
        } catch {
          this.fail("no-sh", null); cx.notify(); return;
        }
        if (token !== this.seq) return;
        if (r.code === 44) { this.fail("missing", null); cx.notify(); return; }
        if (r.code !== 0) {
          this.fail("chunk-failed", `${i + 1} of ${chunks.length}${r.stderr.trim() ? ` — ${r.stderr.trim()}` : ""}`);
          cx.notify(); return;
        }
        const part = Buffer.from(r.stdout, "base64");
        parts.push(part);
        this.loaded = Math.min(size, start + part.length);
        cx.notify();
      }
      const bytes = Buffer.concat(parts);
      dims = imageSize({ bytes, ext });
      if (!dims) { this.fail("unknown-format", null); cx.notify(); return; }
      await this.cacheWrite(rel, bytes);
      if (token !== this.seq) return;
      this.loaded = size;
    }
    this.rel = rel; this.dims = dims; this.state = "ready";
    cx.notify();
  }

  // The cache write lands in data/preview-green/ and then prunes it; both are
  // best-effort — a failed cache write must not blank the picture already in
  // memory, so failures here are swallowed after the fact.
  async cacheWrite(rel, data) {
    try {
      const dir = `${appHome()}/data/preview-green`;
      await mkdir(dir, { recursive: true });
      await writeFile(`${appHome()}/${rel}`, data);
      await this.prune(dir);
    } catch { /* the copy in memory still renders this tab */ }
  }

  async prune(dir) {
    try {
      const names = await readdir(dir);
      const entries = [];
      for (const name of names) {
        try {
          const info = await stat(`${dir}/${name}`);
          if (info.isFile()) entries.push({ name, size: info.size, time: info.mtimeMs });
        } catch { /* vanished between readdir and stat */ }
      }
      for (const name of prunePlan(entries, { maxFiles: PRUNE_FILES, maxBytes: PRUNE_BYTES })) {
        try { await unlink(`${dir}/${name}`); } catch { /* another tab pruned it first */ }
      }
    } catch { /* pruning is best-effort */ }
  }

  // ----- Modes -----

  // A mode switch from the bar. Entering the source view builds the retained
  // read-only editor state here — a live host call, never in render — and
  // only once: Fuente and Ver código share the same state.
  setMode(id, cx) {
    if (!modesFor(this.kind).includes(id) || id === this.mode) return;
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
    cx.notify();
  }

  // ----- Rendering -----

  chip(t, label, color) {
    return h_flex().flex_none().gap(5).items_center()
      .child(div().size(7).rounded(3.5).bg(color))
      .child(div().flex_none().text_size(11).text_color(t.muted).child(label));
  }

  // One mode button, styled like the bar's chips. `active` is the mode in
  // use, so an html's switch shows where you are.
  modeButton(t, label, id, active) {
    return div().flex_none().h(22).px(9).rounded(6).items_center().justify_center()
      .cursor_pointer()
      .bg(active ? t.selection : t.background)
      .border_1().border_color(active ? t.accent : t.border)
      .text_size(11).text_color(active ? t.foreground : t.muted)
      .child(label)
      .on_click((_event, cx) => this.setMode(id, cx));
  }

  // The bar's mode control: an html gets the two-button Estructura/Fuente
  // switch (the active one lit); an svg gets one button labelled with the
  // mode it leads to — Ver código over the picture, Ver imagen over the
  // source. Kinds with one or no modes get nothing.
  modeSwitch(t) {
    const modes = modesFor(this.kind);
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
        .child(this.chip(t, this.target ?? "this computer", this.target ? t.accent : t.muted))
        .child(this.chip(t, "read-only", t.muted))
        .when(this.state === "ready" && modesFor(this.kind ?? "").length > 0, el => el.child(this.modeSwitch(t))))
      .when(!this.file, el => el.child(div().flex_1()).child(this.chip(t, "no file", t.muted)));
  }

  body(t) {
    if (!this.file) {
      return this.note(t, "No file to preview yet — open one from a Files row with the Ver entry, and it lands here on a tab of its own");
    }
    if (this.state === "loading") {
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
    // An html document in Estructura: Herdr's own rich-text render — headings,
    // lists, tables, links — inside a scroll region, with the no-CSS line so
    // nobody wonders why it looks plain.
    if (this.kind === "html") {
      return v_flex().id("preview-green-document").flex_1().min_h(0)
        .child(div().flex_none().px(14).py(6).border_b(1).border_color(t.border)
          .text_size(11).text_color(t.muted)
          .child("Structure only — CSS styles are not drawn. A page with its own stylesheet needs a browser, which this preview does not start yet"))
        .child(v_flex().flex_1().min_h(0).p(14)
          .child(TextView.html("preview-green-structure", this.text).scrollable(true).selectable(true)));
    }
    // Ready: the picture at its fitted size, inside a scroll region so a tab
    // smaller than the picture can still see all of it.
    const s = fitScale(this.dims.width, this.dims.height);
    const rw = Math.max(1, Math.round(this.dims.width * s));
    const rh = Math.max(1, Math.round(this.dims.height * s));
    return v_flex().id("preview-green-picture").flex_1().min_h(0).overflow_scroll().items_start()
      .child(image(this.rel).w(rw).h(rh));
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
