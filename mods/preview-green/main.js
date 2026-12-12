// One image file in its own tab, drawn from bytes fetched off the machine the
// space lives on. Nothing here assumes the file is on the computer the app runs
// on: local files go through Node fs/promises (stat/readFile, no shell), remote
// ones through exec("sh", …, { on }) — the machine is chosen by the same ladder
// editor-green uses (an `on` in props wins, then the space this tab belongs to,
// then this computer). This is T1: image mode only. HTML structure/source modes
// are T2, the Ver entry in better-files is T4, and CSS-faithful HTML pages (a
// headless browser on the remote) are deferred (T3).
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
import { View, div, image } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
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
    this.size = null; this.total = null;
    this.loaded = 0; this.chunkTotal = 0; this.chunkDone = 0;
    this.seq = 0;
    if (file) this.open(file, on ?? this.preferredOn(), cx);
  }

  // Nothing retained to release: the image element is built per render.
  async close(_cx) {}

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
    if (size > FILE_LIMIT) { this.fail("too-large", formatBytes(size)); cx.notify(); return; }
    this.total = size; this.size = size;
    cx.notify();

    // SVG is text: one readTextFile with the machine carried in, cached as-is.
    if (ext === "svg") {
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
      this.dims = dims; this.state = "ready";
      cx.notify(); return;
    }

    // Everything else is binary: cache hit draws with no byte fetched, a miss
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

  // ----- Rendering -----

  chip(t, label, color) {
    return h_flex().flex_none().gap(5).items_center()
      .child(div().size(7).rounded(3.5).bg(color))
      .child(div().flex_none().text_size(11).text_color(t.muted).child(label));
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
        .child(this.chip(t, "read-only", t.muted)))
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
