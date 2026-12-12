// Node tests for the pure parts of preview-green's main.js: the image-header
// size parser (synthetic bytes for every format it must know), the fit-to-box
// scaler, the cache key and the chunk planner, the prune plan, failure
// sentences, the props walk, and the two sh scripts the machine side runs —
// through a real sh, since that is the pipeline a remote read uses.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile, mkdtemp, writeFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { execFileSync } from "node:child_process";

// Host modules are replaced wholesale: `fake` stands in for herdr, gpui-kit
// and gpui-base, like editor-green's main.test.mjs does.
const source = (await readFile(new URL("./main.js", import.meta.url), "utf8"))
  .replace(/^import \{([^}]+)\} from "(?:herdr|gpui-kit|gpui-base)";$/gm, "const {$1} = fake;")
  // Static node: imports do not parse inside a data: module, but the mod needs
  // fs/promises and crypto (files-preview's precedent); inside an async
  // wrapper they become dynamic imports and hand back the same real objects.
  .replace(/^import \{([^}]+)\} from "(node:[^"]+)";$/gm, "const {$1} = await import(\"$2\");")
  .replace(/^export default class ([A-Za-z][A-Za-z0-9_]*)/m, "class $1")
  .replace(/^export /gm, "");
const { default: makeGreen } = await import(
  `data:text/javascript;base64,${Buffer.from(
    ["export default async (fake) => {\n", source,
     "\nreturn { CHUNK, FILE_LIMIT, PRUNE_FILES, PRUNE_BYTES, BOX_W, BOX_H, FETCH_SCRIPT, STAT_SCRIPT,",
     "imageSize, svgSize, fitScale, prunePlan, cacheKey, chunkPlan, fetchFailureMessage, formatBytes,",
     "editorProps, basenameOf, extOf, kindOf, modesFor, modeLabel, otherFileNote, TEXT_LIMIT };\n}"].join(""),
  ).toString("base64")}`
);
const green = await makeGreen(new Proxy({}, { get: (_t, key) => key === "View" ? class {} : undefined }));

// The mode table: what a file kind can be shown as, in order, default first.
test("kindOf sorts a file into image, svg, html or other by its extension", () => {
  for (const ext of ["png", "jpg", "jpeg", "gif", "webp"]) {
    assert.equal(green.kindOf(`/a/b/foto.${ext}`), "image", ext);
    assert.equal(green.kindOf(`/a/b/FOTO.${ext.toUpperCase()}`), "image", `${ext} is case-blind`);
  }
  assert.equal(green.kindOf("/a/b/icon.svg"), "svg");
  assert.equal(green.kindOf("/a/b/ICON.SVG"), "svg");
  for (const ext of ["html", "htm", "xhtml"]) {
    assert.equal(green.kindOf(`/a/b/page.${ext}`), "html", ext);
    assert.equal(green.kindOf(`/a/b/PAGE.${ext.toUpperCase()}`), "html", `${ext} is case-blind`);
  }
  for (const file of ["/a/b/doc.pdf", "/a/b/readme.txt", "/a/b/archive.tar.gz", "/a/b/noext", "/a/b/.hidden"]) {
    assert.equal(green.kindOf(file), "other", file);
  }
});

// The default mode is the first id: an svg opens as a picture (T1), an html
// file opens as Estructura, and nothing else offers a switch at all.
test("modesFor lists the mode ids in order, default first", () => {
  assert.deepEqual(green.modesFor("image"), ["picture"]);
  assert.deepEqual(green.modesFor("svg"), ["picture", "source"]);
  assert.deepEqual(green.modesFor("html"), ["structure", "source"]);
  assert.deepEqual(green.modesFor("other"), []);
  assert.deepEqual(green.modesFor("unknown-kind"), []);
});

test("mode labels are the bar's words, per kind", () => {
  assert.equal(green.modeLabel("structure", "html"), "Estructura");
  assert.equal(green.modeLabel("source", "html"), "Fuente");
  assert.equal(green.modeLabel("picture", "image"), "Imagen");
  // An svg's source toggle is a Ver-código button, not a Fuente chip; the way
  // back is labelled with what it leads to as well.
  assert.equal(green.modeLabel("source", "svg"), "Ver código");
  assert.equal(green.modeLabel("picture", "svg"), "Ver imagen");
  assert.equal(green.modeLabel("structure", "svg"), "Estructura");
  assert.equal(green.modeLabel("mystery", "html"), "mystery");
});

// A file the mod does not preview gets one sentence naming what it is and
// pointing at the editor — the mod is not a generic viewer.
test("a file of another kind is named and sent to the editor", () => {
  assert.match(green.otherFileNote("/a/b/doc.pdf"), /a \.pdf file/);
  assert.match(green.otherFileNote("/a/b/readme.txt"), /a \.txt file/);
  assert.match(green.otherFileNote("/a/b/README"), /without an extension/);
  assert.match(green.otherFileNote("/a/b/archive.tar.gz"), /a \.gz file/);
  assert.match(green.otherFileNote("/a/b/doc.pdf"), /Edit/, "the Files row's editor is named");
  const pdf = green.otherFileNote("/a/b/doc.pdf");
  const txt = green.otherFileNote("/a/b/readme.txt");
  assert.notEqual(pdf, txt, "each extension names its own kind");
});

// The text read limit is readTextFile's own cap (herdr.d.ts: "up to 1 MiB");
// the mod refuses before a byte is read, so the sentence can name the size.
test("the text limit is exactly the 1 MiB readTextFile cap", () => {
  assert.equal(green.TEXT_LIMIT, 1024 * 1024);
});

test("the text-mode failures name their own causes", () => {
  const tooLong = green.fetchFailureMessage({ reason: "too-long", file: "/a/page.html", on: "dev", detail: green.formatBytes(2 * 1024 * 1024) });
  const binary = green.fetchFailureMessage({ reason: "binary", file: "/a/page.html", on: "dev" });
  // Each gets its own sentence, distinct from every other reason's.
  const existing = ["missing", "too-large", "no-sh", "unreadable", "chunk-failed", "unknown-format", "failed"]
    .map(reason => green.fetchFailureMessage({ reason, file: "/a/page.html", on: "dev", detail: "x" }));
  assert.equal(new Set([...existing, tooLong, binary]).size, existing.length + 2, "two new sentences, all distinct");
  assert.match(tooLong, /page\.html on dev/);
  assert.match(tooLong, /2\.0 MB/, "the file's size is named");
  assert.match(tooLong, new RegExp(`${green.formatBytes(green.TEXT_LIMIT).replace(".", "\\.")}`), "the text cap is named");
  assert.match(binary, /NUL/, "a NUL byte is the named cause");
  assert.match(green.fetchFailureMessage({ reason: "binary", file: "/a/x.html" }), /NUL/);
});

// ----- Synthetic picture bytes: the smallest headers that carry a size.

const be32 = n => { const b = Buffer.alloc(4); b.writeUInt32BE(n); return b; };
const le16 = n => { const b = Buffer.alloc(2); b.writeUInt16LE(n); return b; };
const le24 = n => Buffer.from([n & 255, (n >> 8) & 255, (n >> 16) & 255]);

const pngBytes = (w, h) => Buffer.concat([
  Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
  be32(13), Buffer.from("IHDR", "latin1"), be32(w), be32(h), Buffer.alloc(5),
]);

const gifBytes = (w, h) => Buffer.concat([
  Buffer.from("GIF89a", "latin1"), le16(w), le16(h), Buffer.alloc(7),
]);

const jpegBytes = (w, h) => Buffer.concat([
  Buffer.from([0xff, 0xd8]),
  // APP0 filler: FF E0 + length 16 + 14 bytes
  Buffer.from([0xff, 0xe0, 0x00, 0x10]), Buffer.alloc(14),
  // SOF0: FF C0 + length 11 + precision + height + width + 1 component
  Buffer.from([0xff, 0xc0, 0x00, 0x0b, 0x08]), be16be(h), be16be(w),
  Buffer.from([0x01, 0x01, 0x11, 0x00]),
]);
function be16be(n) { return Buffer.from([(n >> 8) & 255, n & 255]); }

const webpChunk = (fourcc, data) => {
  const head = Buffer.alloc(8);
  head.write(fourcc, 0, "latin1");
  head.writeUInt32LE(data.length, 4);
  return Buffer.concat([head, data, data.length % 2 ? Buffer.alloc(1) : Buffer.alloc(0)]);
};
const webpHeader = body => {
  const head = Buffer.alloc(12);
  head.write("RIFF", 0, "latin1");
  head.writeUInt32LE(body.length + 4, 4);
  head.write("WEBP", 8, "latin1");
  return Buffer.concat([head, body]);
};
const webpLossy = (w, h) => webpHeader(webpChunk("VP8 ", Buffer.concat([
  Buffer.from([0x30, 0x01, 0x00]),                       // frame tag
  Buffer.from([0x9d, 0x01, 0x2a]),                       // start code
  le16(w), le16(h),
])));
const webpLossless = (w, h) => {
  const data = Buffer.alloc(5);
  data[0] = 0x2f;
  data.writeUInt32LE((w - 1) | ((h - 1) << 14), 1);
  return webpHeader(webpChunk("VP8L", data));
};
const webpExtended = (w, h) => webpHeader(webpChunk("VP8X", Buffer.concat([
  Buffer.from([0x10, 0x00, 0x00, 0x00]),                 // flags + reserved
  le24(w - 1), le24(h - 1),
])));

test("the image size comes out of every header the mod claims to parse", () => {
  assert.deepEqual(green.imageSize({ bytes: pngBytes(3, 2), ext: "png" }), { width: 3, height: 2 });
  assert.deepEqual(green.imageSize({ bytes: pngBytes(1920, 1080), ext: "png" }), { width: 1920, height: 1080 });
  assert.deepEqual(green.imageSize({ bytes: gifBytes(5, 7), ext: "gif" }), { width: 5, height: 7 });
  assert.deepEqual(green.imageSize({ bytes: jpegBytes(4, 3), ext: "jpg" }), { width: 4, height: 3 });
  assert.deepEqual(green.imageSize({ bytes: jpegBytes(4000, 3000), ext: "jpeg" }), { width: 4000, height: 3000 });
  assert.deepEqual(green.imageSize({ bytes: webpLossy(6, 4), ext: "webp" }), { width: 6, height: 4 });
  assert.deepEqual(green.imageSize({ bytes: webpLossless(10, 20), ext: "webp" }), { width: 10, height: 20 });
  assert.deepEqual(green.imageSize({ bytes: webpExtended(100, 50), ext: "webp" }), { width: 100, height: 50 });
  // The magic decides, so a wrong extension still parses.
  assert.deepEqual(green.imageSize({ bytes: pngBytes(9, 8), ext: "jpg" }), { width: 9, height: 8 });
});

test("SVG takes its size from width/height, then from the viewBox, never from a percentage", () => {
  assert.deepEqual(green.svgSize('<svg xmlns="http://www.w3.org/2000/svg" width="120" height="80"><rect width="120" height="80"/></svg>'),
    { width: 120, height: 80 });
  assert.deepEqual(green.svgSize("<svg width='64.5' height='32.2'></svg>"), { width: 65, height: 32 });
  assert.deepEqual(green.svgSize('<svg viewBox="0 0 300 200"></svg>'), { width: 300, height: 200 });
  assert.deepEqual(green.svgSize('<svg viewBox="10,20 64,32"></svg>'), { width: 64, height: 32 });
  assert.deepEqual(green.svgSize('<svg width="50%" viewBox="0 0 64 32"></svg>'), { width: 64, height: 32 });
  assert.deepEqual(green.svgSize('<svg width="50%" height="30"></svg>'), null);
  assert.deepEqual(green.svgSize("<svg></svg>"), null);
  assert.deepEqual(green.svgSize("not a picture"), null);
  assert.deepEqual(green.imageSize({ text: '<svg viewBox="0 0 300 200"></svg>', ext: "svg" }), { width: 300, height: 200 });
});

test("a size that cannot be read is null, and the caller must refuse to draw", () => {
  assert.equal(green.imageSize({ bytes: Buffer.from([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]), ext: "png" }), null);
  assert.equal(green.imageSize({ bytes: Buffer.alloc(0), ext: "png" }), null);
  assert.equal(green.imageSize({ bytes: null, ext: "png" }), null);
  assert.equal(green.imageSize({ bytes: pngBytes(5, 5).subarray(0, 16), ext: "png" }), null, "truncated IHDR");
  assert.equal(green.imageSize({ bytes: webpLossy(6, 4).subarray(0, 24), ext: "webp" }), null, "truncated VP8");
});

test("the fitted size stays inside the box, never upscales, and never distorts", () => {
  assert.equal(green.fitScale(100, 80), 1, "a small picture is drawn 1:1");
  assert.equal(green.fitScale(green.BOX_W, green.BOX_H), 1, "an exact fit is 1:1");
  assert.equal(green.fitScale(0, 0), 0, "an unknown size draws nothing");
  assert.equal(green.fitScale(0, 100), 0);
  for (const [w, h] of [[1234, 777], [3000, 2000], [2000, 3000], [640, 480], [5000, 500]]) {
    const s = green.fitScale(w, h);
    const rw = Math.max(1, Math.round(w * s)), rh = Math.max(1, Math.round(h * s));
    assert.ok(rw <= green.BOX_W && rh <= green.BOX_H, `${w}x${h} drew ${rw}x${rh}, outside the box`);
    assert.ok(Math.abs(rw / rh / (w / h) - 1) < 0.02, `${w}x${h} drew ${rw}x${rh}, distorted`);
    if (w <= green.BOX_W && h <= green.BOX_H) assert.equal(s, 1, `${w}x${h} must not be upscaled`);
  }
  assert.ok(Math.abs(green.fitScale(1800, 1280) - 0.5) < 1e-9, "the wide axis sets the scale");
  assert.ok(Math.abs(green.fitScale(100, 2000) - 0.32) < 1e-9, "the tall axis sets the scale");
});

test("the cache key notices every change the spec names", () => {
  const key = green.cacheKey({ on: "dev", path: "/a.png", mtime: 123, size: 5 });
  assert.equal(/^[0-9a-f]{32}$/.test(key), true, "32 hex characters");
  assert.equal(key, green.cacheKey({ on: "dev", path: "/a.png", mtime: 123, size: 5 }), "stable");
  assert.notEqual(key, green.cacheKey({ on: null, path: "/a.png", mtime: 123, size: 5 }), "machine");
  assert.notEqual(key, green.cacheKey({ on: "dev", path: "/a.png", mtime: 124, size: 5 }), "mtime");
  assert.notEqual(key, green.cacheKey({ on: "dev", path: "/a.png", mtime: 123, size: 6 }), "size");
  assert.notEqual(key, green.cacheKey({ on: "dev", path: "/b.png", mtime: 123, size: 5 }), "path");
  // NUL separators: no field can bleed into the next.
  assert.notEqual(green.cacheKey({ on: "d", path: "ev/x", mtime: 1, size: 2 }),
    green.cacheKey({ on: "dev/x", path: "e", mtime: 1, size: 2 }));
});

test("the chunk plan covers a file exactly, CHUNK bytes at a time", () => {
  assert.deepEqual(green.chunkPlan(0), []);
  assert.deepEqual(green.chunkPlan(green.CHUNK), [{ start: 0, count: green.CHUNK }]);
  assert.deepEqual(green.chunkPlan(green.CHUNK + 1),
    [{ start: 0, count: green.CHUNK }, { start: green.CHUNK, count: 1 }]);
  const five = green.chunkPlan(5_000_000);
  assert.equal(five.length, 3);
  assert.equal(five[2].count, 1_000_000);
  assert.equal(five.reduce((sum, c) => sum + c.count, 0), 5_000_000);
  assert.equal(five.map(c => c.start).join(","), "0,2000000,4000000");
});

test("the prune plan drops oldest first until files and bytes both fit", () => {
  const e = (name, size, time) => ({ name, size, time });
  assert.deepEqual(green.prunePlan([e("a", 100, 1), e("b", 100, 2)], { maxFiles: 5, maxBytes: 1000 }), []);
  assert.deepEqual(green.prunePlan([e("a", 100, 1), e("b", 100, 2), e("c", 100, 3)], { maxFiles: 2, maxBytes: 1000 }), ["a"]);
  assert.deepEqual(green.prunePlan([e("a", 400, 1), e("b", 400, 2), e("c", 400, 3)], { maxFiles: 10, maxBytes: 500 }), ["a", "b"]);
  assert.deepEqual(green.prunePlan([e("c", 100, 3), e("a", 100, 1), e("b", 100, 2)], { maxFiles: 1, maxBytes: 10_000 }), ["a", "b"]);
  assert.deepEqual(green.prunePlan([], { maxFiles: 2, maxBytes: 2 }), []);
});

test("every failure names its own cause, and the machine appears when there is one", () => {
  const cases = {
    missing: green.fetchFailureMessage({ reason: "missing", on: "dev" }),
    "too-large": green.fetchFailureMessage({ reason: "too-large", file: "/a.png", on: "dev", detail: "60.0 MB" }),
    "no-sh": green.fetchFailureMessage({ reason: "no-sh", on: "dev" }),
    unreadable: green.fetchFailureMessage({ reason: "unreadable", file: "/a.png", on: "dev", detail: "EACCES" }),
    "chunk-failed": green.fetchFailureMessage({ reason: "chunk-failed", file: "/a.png", on: "dev", detail: "2 of 30" }),
    "unknown-format": green.fetchFailureMessage({ reason: "unknown-format", file: "/a.png", on: "dev" }),
    failed: green.fetchFailureMessage({ reason: "failed", file: "/a.png", on: "dev", detail: "boom" }),
  };
  assert.equal(new Set(Object.values(cases)).size, Object.keys(cases).length, "each case gets its own sentence");
  assert.match(cases.missing, /not there on dev/);
  assert.match(green.fetchFailureMessage({ reason: "missing" }), /not there, so/);
  assert.match(cases["too-large"], /60\.0 MB/);
  assert.match(cases["too-large"], new RegExp(`${green.formatBytes(green.FILE_LIMIT).replace(".", "\\.")}`), "the cap is named");
  assert.match(cases["no-sh"], /no sh/);
  assert.match(cases.unreadable, /EACCES/);
  assert.match(cases["chunk-failed"], /chunk 2 of 30/);
  assert.match(cases["unknown-format"], /stretch/);
  assert.match(cases.failed, /boom/);
});

test("sizes read as B, KB, MB with one decimal", () => {
  assert.equal(green.formatBytes(0), "0 B");
  assert.equal(green.formatBytes(1023), "1023 B");
  assert.equal(green.formatBytes(1024), "1.0 KB");
  assert.equal(green.formatBytes(2048), "2.0 KB");
  assert.equal(green.formatBytes(5 * 1024 * 1024), "5.0 MB");
  assert.equal(green.formatBytes(1024 ** 3), "1.0 GB");
  assert.equal(green.formatBytes(null), "?");
  assert.equal(green.formatBytes(-1), "?");
});

test("paths split into basename and extension, whatever the separator", () => {
  assert.equal(green.basenameOf("/a/b/le résumé.png"), "le résumé.png");
  assert.equal(green.basenameOf("C:\\a\\b\\out.webp"), "out.webp");
  assert.equal(green.extOf("/a/b/Foto.PNG"), "png");
  assert.equal(green.extOf("noext"), "");
  assert.equal(green.extOf(".hidden"), "");
  assert.equal(green.extOf("/a/b/archive.tar.gz"), "gz");
});

test("props are found whatever shape the host hands over", () => {
  const want = { file: "/a/b.png", on: "dev-machine" };
  assert.deepEqual(green.editorProps({ file: "/a/b.png", on: "dev-machine" }), want);
  assert.deepEqual(green.editorProps('{"file":"/a/b.png","on":"dev-machine"}'), want);
  assert.deepEqual(green.editorProps({ mod: "preview-green", props: '{"file":"/a/b.png","on":"dev-machine"}' }), want);
  assert.deepEqual(green.editorProps({ props: { file: "/a/b.png", on: "dev-machine" } }), want);
  assert.deepEqual(green.editorProps({ tab: "pane", target: { pane: "p1", terminal: "t1" }, file: "/a/b.png", on: "dev-machine" }), want);
  assert.deepEqual(green.editorProps({ tab: "pane", content: { props: { file: "/a/b.png", on: "dev-machine" } } }), want);
  assert.deepEqual(green.editorProps(undefined), { file: null, on: null });
  assert.deepEqual(green.editorProps({ file: "   " }), { file: null, on: null });
  assert.deepEqual(green.editorProps("not json"), { file: null, on: null });
  assert.deepEqual(green.editorProps({ on: "dev-machine" }), { file: null, on: "dev-machine" });
});

test("the fetch script hands back exact base64 slices without newlines, and exits 44 for a missing file", async () => {
  const dir = await mkdtemp(join(tmpdir(), "preview-green-fetch-"));
  const file = join(dir, "le résumé foto.png");
  try {
    const bytes = Buffer.alloc(1500);
    for (let i = 0; i < bytes.length; i++) bytes[i] = i % 251;
    await writeFile(file, bytes);
    const run = (path, start, count) => execFileSync("sh",
      ["-c", green.FETCH_SCRIPT, "preview-green", path, String(start), String(count)],
      { maxBuffer: 16 * 1024 * 1024 });
    const whole = run(file, 0, 1500);
    assert.equal(whole.includes(0x0a), false, "no newlines in the base64");
    assert.deepEqual(Buffer.from(whole.toString(), "base64"), bytes);
    // A later chunk is a true slice of the file, the way chunk 2 of 30 reads.
    const tail = run(file, 1000, 500);
    assert.deepEqual(Buffer.from(tail.toString(), "base64"), bytes.subarray(1000));
    let status = 0;
    try { run(join(dir, "nope.png"), 0, 100); } catch (error) { status = error.status; }
    assert.equal(status, 44, "a missing file is exit 44, its own case");
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test("the stat script answers size and epoch mtime, and exit 44 for a missing file", async () => {
  const dir = await mkdtemp(join(tmpdir(), "preview-green-stat-"));
  const file = join(dir, "foto.png");
  try {
    await writeFile(file, Buffer.alloc(1500));
    const out = execFileSync("sh", ["-c", green.STAT_SCRIPT, "preview-green", file]).toString().trim().split(/\s+/);
    assert.equal(Number(out[0]), 1500);
    assert.ok(Number.isFinite(Number(out[1])), "an epoch mtime comes with the size");
    let status = 0;
    try { execFileSync("sh", ["-c", green.STAT_SCRIPT, "preview-green", join(dir, "nope.png")]); } catch (error) { status = error.status; }
    assert.equal(status, 44);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});
