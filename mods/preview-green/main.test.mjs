// Tests for preview-green's pure pieces and for the POSIX half of its shell
// transport, run by real Node (`node --test mods/preview-green/`). The test
// file itself runs under Node, so it uses Node's own modules through their
// bare names — but never the prefixed spellings of those names and never the
// byte wrapper type, because the shipped mod must stay free of both and a grep
// over main.js proves it. The tests themselves use node:test, like the other
// mods in this repo, so the runner counts them one by one. Host modules (herdr, gpui-kit,
// gpui-base) are replaced wholesale by `fake`, the way editor-green's tests
// do; the mod source is loaded from a data: URL with its imports rewritten to
// read from that fake.
import { test } from "node:test";
import assert from "assert";
import { mkdtemp, writeFile, rm, stat as fsStat, utimes } from "fs/promises";
import { tmpdir } from "os";
import { join } from "path";
import { execFileSync } from "child_process";

const source = await (await import("fs/promises")).readFile(new URL("./main.js", import.meta.url), "utf8");
const transformed = source
  .replace(/^import \{([^}]+)\} from "(?:herdr|gpui-kit|gpui-base)";$/gm, "const {$1} = fake;")
  .replace(/^export default class ([A-Za-z][A-Za-z0-9_]*)/m, "class $1")
  .replace(/^export /gm, "");
const { default: makeGreen } = await import(
  `data:text/javascript,${encodeURIComponent("export default (fake) => {\n" + transformed
    + "\nreturn { CHUNK, FILE_LIMIT, PRUNE_FILES, PRUNE_BYTES, BOX_W, BOX_H, TEXT_LIMIT, HEAD_BYTES, PART_CHARS, FETCH_SCRIPT, STAT_SCRIPT, LIST_SCRIPT, JOIN_SCRIPT, MKDIR_SCRIPT, RM_SCRIPT, imageSize, svgSize, fitScale, prunePlan, parseListing, cacheKey, fnv1a, chunkPlan, partPlan, partName, fetchFailureMessage, formatBytes, editorProps, basenameOf, extOf, kindOf, modesFor, modeLabel, otherFileNote, fromBase64, decodeBase64Pure, encodeBase64, utf16le, psEscape, psEncodeScript, shellFor, statCommand, fetchCommand, listCommand, joinCommand, mkdirCommand, removeCommand, psStatScript, psFetchScript, psListScript, psJoinScript, psMkdirScript, psRemoveScript, concatBytes };\n}")}`
);
const green = await makeGreen(new Proxy({}, { get: (_t, key) => key === "View" ? class {} : undefined }));

// A plain pass/fail harness: every test is awaited, failures name the test,
// and one failure fails the file (so the runner above reports it).

// Small byte helpers, standing in for the wrapper type the tests may not
// spell: every fixture below is a plain Uint8Array view.
const u8 = (...arr) => Uint8Array.from(arr);
const cat = (...list) => green.concatBytes(list);
const be32 = n => u8((n >>> 24) & 255, (n >>> 16) & 255, (n >>> 8) & 255, n & 255);
const le16 = n => u8(n & 255, (n >> 8) & 255);
const le24 = n => u8(n & 255, (n >> 8) & 255, (n >>> 16) & 255);
const le32 = n => u8(n & 255, (n >>> 8) & 255, (n >>> 16) & 255, (n >>> 24) & 255);
const latin = s => Uint8Array.from([...s].map(c => c.charCodeAt(0) & 255));
const zeros = n => new Uint8Array(n);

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

const pngBytes = (w, h) => cat(
  u8(0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a),
  be32(13), latin("IHDR"), be32(w), be32(h), zeros(5),
);

const gifBytes = (w, h) => cat(latin("GIF89a"), le16(w), le16(h), zeros(7));

const jpegBytes = (w, h) => cat(
  u8(0xff, 0xd8),
  // APP0 filler: FF E0 + length 16 + 14 bytes
  u8(0xff, 0xe0, 0x00, 0x10), zeros(14),
  // SOF0: FF C0 + length 11 + precision + height + width + 1 component
  u8(0xff, 0xc0, 0x00, 0x0b, 0x08), u8((h >> 8) & 255, h & 255), u8((w >> 8) & 255, w & 255),
  u8(0x01, 0x01, 0x11, 0x00),
);

const webpChunk = (fourcc, data) => {
  const head = cat(latin(fourcc), le32(data.length));
  return cat(head, data, data.length % 2 ? zeros(1) : zeros(0));
};
const webpHeader = body => cat(latin("RIFF"), le32(body.length + 4), latin("WEBP"), body);
const webpLossy = (w, h) => webpHeader(webpChunk("VP8 ", cat(
  u8(0x30, 0x01, 0x00),                       // frame tag
  u8(0x9d, 0x01, 0x2a),                       // start code
  le16(w), le16(h),
)));
const webpLossless = (w, h) => {
  const data = zeros(5);
  data[0] = 0x2f;
  const bits = (w - 1) | ((h - 1) << 14);
  data.set(le32(bits), 1);
  return webpHeader(webpChunk("VP8L", data));
};
const webpExtended = (w, h) => webpHeader(webpChunk("VP8X", cat(
  u8(0x10, 0x00, 0x00, 0x00),                 // flags + reserved
  le24(w - 1), le24(h - 1),
)));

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
  assert.equal(green.imageSize({ bytes: u8(1, 2, 3, 4, 5, 6, 7, 8, 9, 10), ext: "png" }), null);
  assert.equal(green.imageSize({ bytes: zeros(0), ext: "png" }), null);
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

// The cache key is FNV-1a 32-bit (the runtime has no hash module), hex-padded,
// with the size in hex after a dash: <hash>-<sizehex>.
test("the cache key is FNV-1a with the size in hex, and notices every change the spec names", () => {
  const key = green.cacheKey({ on: "dev", path: "/a.png", mtime: 123, size: 5 });
  assert.match(key, /^[0-9a-f]{8}-[0-9a-f]+$/, "hash-sizehex shape");
  assert.ok(key.endsWith("-5"), "the size rides in hex beside the hash");
  assert.ok(green.cacheKey({ on: "dev", path: "/a.png", mtime: 123, size: 255 }).endsWith("-ff"));
  assert.equal(key, green.cacheKey({ on: "dev", path: "/a.png", mtime: 123, size: 5 }), "stable");
  assert.notEqual(key, green.cacheKey({ on: null, path: "/a.png", mtime: 123, size: 5 }), "machine");
  assert.notEqual(key, green.cacheKey({ on: "dev", path: "/a.png", mtime: 124, size: 5 }), "mtime");
  assert.notEqual(key, green.cacheKey({ on: "dev", path: "/a.png", mtime: 123, size: 6 }), "size");
  assert.notEqual(key, green.cacheKey({ on: "dev", path: "/b.png", mtime: 123, size: 5 }), "path");
  // NUL separators: no field can bleed into the next.
  assert.notEqual(green.cacheKey({ on: "d", path: "ev/x", mtime: 1, size: 2 }),
    green.cacheKey({ on: "dev/x", path: "e", mtime: 1, size: 2 }));
});

test("fnv1a is the standard 32-bit hash, hex-padded", () => {
  assert.equal(green.fnv1a(""), "811c9dc5");
  assert.equal(green.fnv1a("hello"), "4f9f2cab");
  assert.equal(green.fnv1a("a"), "e40c292c");
  for (const text of ["", "x", "preview-green", "le résumé"]) {
    assert.match(green.fnv1a(text), /^[0-9a-f]{8}$/, "always 8 hex characters, padded");
  }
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

// The write plan: base64 lands in parts of at most 1,000,000 characters, with
// zero-padded names so a lexical sort keeps the order.
test("the part plan slices the base64 text into 1,000,000-character parts", () => {
  assert.deepEqual(green.partPlan(0), []);
  assert.deepEqual(green.partPlan(1), [{ start: 0, count: 1 }]);
  assert.deepEqual(green.partPlan(green.PART_CHARS), [{ start: 0, count: green.PART_CHARS }]);
  const big = green.partPlan(2_500_000);
  assert.deepEqual(big, [{ start: 0, count: 1_000_000 }, { start: 1_000_000, count: 1_000_000 }, { start: 2_000_000, count: 500_000 }]);
  const full = green.partPlan(50 * 1024 * 1024 * 4 / 3);
  assert.ok(full.length <= 999, "three padded digits hold every part a 50 MB file needs");
  assert.equal(full.reduce((sum, p) => sum + p.count, 0), 50 * 1024 * 1024 * 4 / 3);
});

test("part names are zero-padded so a lexical sort keeps the order", () => {
  assert.equal(green.partName("1a2b3c4d-5dc", 0), "1a2b3c4d-5dc.000.b64");
  assert.equal(green.partName("1a2b3c4d-5dc", 7), "1a2b3c4d-5dc.007.b64");
  assert.equal(green.partName("1a2b3c4d-5dc", 12), "1a2b3c4d-5dc.012.b64");
  assert.equal(green.partName("1a2b3c4d-5dc", 345), "1a2b3c4d-5dc.345.b64");
  const names = [0, 1, 10, 100].map(i => green.partName("k", i)).sort();
  assert.deepEqual(names, ["k.000.b64", "k.001.b64", "k.010.b64", "k.100.b64"], "lexical order is numeric order");
});

// The prune listing arrives as data from the local shell: name, tab, size,
// tab, epoch mtime per line; malformed lines are skipped.
test("parseListing reads the shell listing and skips malformed lines", () => {
  assert.deepEqual(green.parseListing("a.png\t100\t5\n"), [{ name: "a.png", size: 100, time: 5 }]);
  assert.deepEqual(
    green.parseListing("a.png\t100\t5\nb.webp\t2000000\t9\n\nbadline\nonly\ttwo\nx\t1\t2\t3\n"),
    [{ name: "a.png", size: 100, time: 5 }, { name: "b.webp", size: 2000000, time: 9 }],
  );
  assert.deepEqual(green.parseListing(""), []);
  assert.deepEqual(green.parseListing(null), []);
  assert.deepEqual(green.parseListing("a.png\tnot-a-number\t5\n"), []);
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
    "cache-write": green.fetchFailureMessage({ reason: "cache-write", file: "/a.png", on: "dev" }),
    "cache-decode": green.fetchFailureMessage({ reason: "cache-decode", file: "/a.png", on: "dev", detail: "the join script exited 70" }),
    "unknown-format": green.fetchFailureMessage({ reason: "unknown-format", file: "/a.png", on: "dev" }),
    failed: green.fetchFailureMessage({ reason: "failed", file: "/a.png", on: "dev", detail: "boom" }),
  };
  assert.equal(new Set(Object.values(cases)).size, Object.keys(cases).length, "each case gets its own sentence");
  assert.match(cases.missing, /not there on dev/);
  assert.match(green.fetchFailureMessage({ reason: "missing" }), /not there, so/);
  assert.match(cases["too-large"], /60\.0 MB/);
  assert.match(cases["too-large"], new RegExp(`${green.formatBytes(green.FILE_LIMIT).replace(".", "\\.")}`), "the cap is named");
  assert.match(cases["no-sh"], /no sh/);
  // A local shell failure names this computer, not a remote machine.
  const localShell = green.fetchFailureMessage({ reason: "no-sh" });
  assert.match(localShell, /this computer/);
  assert.match(localShell, /shell/);
  assert.notEqual(localShell, cases["no-sh"], "local and remote shell failures get their own sentences");
  assert.match(cases.unreadable, /EACCES/);
  assert.match(cases["chunk-failed"], /chunk 2 of 30/);
  assert.match(cases["cache-write"], /could not be written/);
  assert.match(cases["cache-decode"], /put together from its parts/);
  assert.match(cases["cache-decode"], /join script exited 70/, "the shell's word rides along as detail");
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

// ----- Base64 in plain JS: the atob path, and the pure decoder behind it.

test("encodeBase64 is chunked btoa, safe for a spread of any size", () => {
  assert.equal(green.encodeBase64(latin("Hello")), "SGVsbG8=");
  assert.equal(green.encodeBase64(zeros(0)), "");
  // Well past one chunk (32766 bytes), so the join across chunks is exercised.
  const bytes = zeros(100_000);
  for (let i = 0; i < bytes.length; i++) bytes[i] = (i * 7 + 13) & 255;
  assert.deepEqual(green.decodeBase64Pure(green.encodeBase64(bytes)), bytes);
});

test("fromBase64 decodes with atob when the runtime proves it", () => {
  assert.equal(typeof atob, "function", "node proves the global; the live app proved it via editor-green");
  assert.deepEqual(green.fromBase64("SGVsbG8="), latin("Hello"));
  assert.deepEqual(green.fromBase64("SGVs\nbG8=\n"), latin("Hello"), "whitespace is ignored");
  assert.equal(green.fromBase64("").length, 0);
});

test("the pure decoder needs nothing of the host, padding or not", () => {
  assert.deepEqual(green.decodeBase64Pure("SGVsbG8="), latin("Hello"));
  assert.deepEqual(green.decodeBase64Pure("SGVsbG8"), latin("Hello"), "no padding");
  assert.deepEqual(green.decodeBase64Pure("SGVsbG8h"), latin("Hello!"));
  assert.deepEqual(green.decodeBase64Pure("QQ=="), u8(65));
  assert.deepEqual(green.decodeBase64Pure("Q Q=="), u8(65), "whitespace is skipped");
  assert.deepEqual(green.decodeBase64Pure(""), zeros(0));
  assert.throws(() => green.decodeBase64Pure("!!!"), "a stray character is an error, not silence");
  // Every 1..3-byte tail decodes to itself: the bit-packing across groups.
  for (let n = 1; n <= 100; n++) {
    const bytes = zeros(n);
    for (let i = 0; i < n; i++) bytes[i] = (i * 31 + 7) & 255;
    assert.deepEqual(green.decodeBase64Pure(green.encodeBase64(bytes)), bytes, `round trip at ${n} bytes`);
  }
});

test("concatBytes joins decoded chunks into one array", () => {
  assert.deepEqual(green.concatBytes([latin("ab"), latin("cd"), zeros(0)]), latin("abcd"));
  assert.equal(green.concatBytes([]).length, 0);
});

// ----- UTF-16LE and the encoded PowerShell command.

test("utf16le is the low byte first, surrogates included", () => {
  assert.deepEqual(green.utf16le("A"), u8(65, 0));
  assert.deepEqual(green.utf16le("é"), u8(0xe9, 0));
  assert.deepEqual(green.utf16le(""), zeros(0));
  // Decode side: a round trip through the bytes.
  const text = "Test-Path 'le résumé.png'";
  const bytes = green.utf16le(text);
  let back = "";
  for (let i = 0; i < bytes.length; i += 2) back += String.fromCharCode(bytes[i] | (bytes[i + 1] << 8));
  assert.equal(back, text);
});

test("psEscape doubles single quotes inside one literal", () => {
  assert.equal(green.psEscape("plain"), "'plain'");
  assert.equal(green.psEscape("it's"), "'it''s'");
  assert.equal(green.psEscape(""), "''");
});

test("the encoded PowerShell command survives its round trip", () => {
  const script = "$p = 'C:\\a b\\le résumé.png'\nTest-Path -LiteralPath $p";
  const command = green.statCommand("C:\\a b\\le résumé.png", null, "windows");
  assert.equal(command.program, "powershell.exe");
  assert.deepEqual(command.argv.slice(0, 3), ["-NoProfile", "-NonInteractive", "-EncodedCommand"]);
  const encoded = command.argv[3];
  assert.match(encoded, /^[A-Za-z0-9+/=]+$/, "base64, no newlines");
  const bytes = green.fromBase64(encoded);
  let back = "";
  for (let i = 0; i < bytes.length; i += 2) back += String.fromCharCode(bytes[i] | (bytes[i + 1] << 8));
  assert.equal(back, green.psStatScript("C:\\a b\\le résumé.png"));
  assert.match(back, /'C:\\a b\\le résumé\.png'/, "the path rides inside the script, escaped");
});

// ----- Platform script selection: on wins (sh, always); locally
// ----- window()?.platform picks PowerShell for "windows", sh otherwise.

test("shellFor maps windows to PowerShell and everything else to sh", () => {
  assert.equal(green.shellFor("windows"), "powershell");
  assert.equal(green.shellFor("linux"), "sh");
  assert.equal(green.shellFor("macos"), "sh");
  assert.equal(green.shellFor(null), "sh");
  assert.equal(green.shellFor(undefined), "sh");
});

test("a remote read always runs sh, whatever this computer is", () => {
  const stat = green.statCommand("/a/b.png", "dev", "windows");
  assert.equal(stat.program, "sh");
  assert.deepEqual(stat.argv, ["-c", green.STAT_SCRIPT, "preview-green", "/a/b.png"]);
  const fetch = green.fetchCommand("/a/b.png", 2000, 100, "dev", "windows");
  assert.equal(fetch.program, "sh");
  assert.deepEqual(fetch.argv, ["-c", green.FETCH_SCRIPT, "preview-green", "/a/b.png", "2000", "100"]);
});

test("the local POSIX commands are the same sh scripts, no machine carried", () => {
  const stat = green.statCommand("/a/b.png", null, "macos");
  assert.equal(stat.program, "sh");
  assert.deepEqual(stat.argv, ["-c", green.STAT_SCRIPT, "preview-green", "/a/b.png"]);
  const fetch = green.fetchCommand("/a/b.png", 0, 1500, null, "linux");
  assert.equal(fetch.program, "sh");
  assert.deepEqual(fetch.argv, ["-c", green.FETCH_SCRIPT, "preview-green", "/a/b.png", "0", "1500"]);
  const list = green.listCommand("/cache", "macos");
  assert.equal(list.program, "sh");
  assert.deepEqual(list.argv, ["-c", green.LIST_SCRIPT, "preview-green", "/cache"]);
  const mkdir = green.mkdirCommand("/cache", null);
  assert.equal(mkdir.program, "sh");
  assert.deepEqual(mkdir.argv, ["-c", green.MKDIR_SCRIPT, "preview-green", "/cache"]);
});

test("the local Windows commands are encoded PowerShell with paths embedded", () => {
  const decodeArgv = command => {
    const bytes = green.fromBase64(command.argv[3]);
    let back = "";
    for (let i = 0; i < bytes.length; i += 2) back += String.fromCharCode(bytes[i] | (bytes[i + 1] << 8));
    return back;
  };
  const stat = green.statCommand("C:\\a\\b.png", null, "windows");
  assert.equal(stat.program, "powershell.exe");
  const statScript = decodeArgv(stat);
  assert.match(statScript, /Test-Path -LiteralPath/);
  assert.match(statScript, /Get-Item -LiteralPath/);
  assert.match(statScript, /'C:\\a\\b\.png'/, "the path is embedded, quote-escaped");
  assert.match(statScript, /LastWriteTimeUtc\.Ticks/, "epoch seconds come from the ticks");
  assert.equal(statScript.includes("44"), true, "a missing file exits 44, like the sh script");

  const fetch = green.fetchCommand("C:\\a\\b.png", 2000, 100, null, "windows");
  const fetchScript = decodeArgv(fetch);
  assert.match(fetchScript, /OpenRead/);
  assert.match(fetchScript, /Seek\(/, "the range read seeks, it does not read the whole file");
  assert.match(fetchScript, /\$f\.Read\(/);
  assert.match(fetchScript, /ToBase64String/);
  assert.match(fetchScript, /\$start = 2000; \$c = 100/, "start and count are embedded as numbers");

  const list = green.listCommand("C:\\cache", "windows");
  assert.match(decodeArgv(list), /Get-ChildItem -LiteralPath/);

  const join = green.joinCommand("C:\\cache", "1a2b3c4d-5dc", "png", 3, "windows");
  const joinScript = decodeArgv(join);
  assert.match(joinScript, /FromBase64String/);
  assert.match(joinScript, /WriteAllBytes/, "the bytes land through the file API");
  assert.match(joinScript, /\.tmp/, "the tmp name comes first");
  assert.match(joinScript, /Move-Item -LiteralPath \$tmp/, "the rename happens in the same call");
  assert.match(joinScript, /Remove-Item/, "the parts are removed in the same call");
  assert.match(joinScript, /'1a2b3c4d-5dc'/);

  const mkdir = green.mkdirCommand("C:\\cache", "windows");
  assert.match(decodeArgv(mkdir), /New-Item -ItemType Directory -Force/);

  const remove = green.removeCommand("C:\\cache", ["k.000.b64", "k.001.b64"], "windows");
  const removeScript = decodeArgv(remove);
  assert.match(removeScript, /Remove-Item -LiteralPath \(Join-Path \$d \$n\)/);
  assert.match(removeScript, /'k\.000\.b64','k\.001\.b64'/);
  assert.equal(green.removeCommand("C:\\cache", [], "windows"), null, "no names, no call");
  assert.equal(green.removeCommand("C:\\cache", [], "macos"), null);
});

test("the emitted POSIX scripts mention the right commands", () => {
  assert.match(green.FETCH_SCRIPT, /tail -c \+\$\(\(start\+1\)\)/);
  assert.match(green.FETCH_SCRIPT, /head -c "\$count"/);
  assert.match(green.FETCH_SCRIPT, /base64 \| tr -d/);
  assert.match(green.FETCH_SCRIPT, /exit 44/);
  assert.match(green.STAT_SCRIPT, /stat -c "%s %Y"/);
  assert.match(green.STAT_SCRIPT, /stat -f "%z %m"/, "BSD/macOS spelling second");
  assert.match(green.LIST_SCRIPT, /stat -c %s/);
  assert.match(green.LIST_SCRIPT, /stat -f %z/);
  assert.match(green.LIST_SCRIPT, /stat -c %Y/);
  assert.match(green.LIST_SCRIPT, /stat -f %m/, "BSD/macOS spelling second");
  assert.match(green.LIST_SCRIPT, /exit 0/, "a missing folder is an empty success");
  assert.match(green.JOIN_SCRIPT, /base64 -d/);
  assert.match(green.JOIN_SCRIPT, /base64 -D/, "older macOS spells decode with a capital D");
  assert.match(green.JOIN_SCRIPT, /\.tmp/, "the bytes land in a tmp file first");
  assert.match(green.JOIN_SCRIPT, /mv -f "\$d\/\$key\.\$ext\.tmp" "\$d\/\$key\.\$ext"/, "the rename happens in the same call");
  assert.match(green.JOIN_SCRIPT, /rm -f "\$d\/\$key/, "the parts are removed in the same call");
  assert.match(green.JOIN_SCRIPT, /exit 70/, "a failed join has its own exit");
  assert.match(green.MKDIR_SCRIPT, /mkdir -p "\$1"/);
  assert.match(green.RM_SCRIPT, /rm -f -- "\$d\/\$n"/);
});

// ----- The POSIX half of the transport, run for real through sh. (The
// ----- PowerShell branch cannot be executed in this environment: it is
// ----- pinned by the script-content tests above, and its failure modes are
// ----- said so in the body sentences, never an empty panel.)

test("the fetch script hands back exact base64 slices without newlines, and exits 44 for a missing file", () => {
  return withTempDir(async dir => {
    const file = join(dir, "le résumé foto.png");
    const bytes = zeros(1500);
    for (let i = 0; i < bytes.length; i++) bytes[i] = i % 251;
    await writeFile(file, bytes);
    const run = (path, start, count) => execFileSync("sh",
      ["-c", green.FETCH_SCRIPT, "preview-green", path, String(start), String(count)]);
    const whole = run(file, 0, 1500);
    assert.equal(whole.includes(0x0a), false, "no newlines in the base64");
    assert.deepEqual(green.fromBase64(whole.toString()), bytes);
    // A later chunk is a true slice of the file, the way chunk 2 of 30 reads.
    const tail = run(file, 1000, 500);
    assert.deepEqual(green.fromBase64(tail.toString()), bytes.subarray(1000));
    let status = 0;
    try { run(join(dir, "nope.png"), 0, 100); } catch (error) { status = error.status; }
    assert.equal(status, 44, "a missing file is exit 44, its own case");
  });
});

test("the stat script answers size and epoch mtime, and exit 44 for a missing file", () => {
  return withTempDir(async dir => {
    const file = join(dir, "foto.png");
    await writeFile(file, zeros(1500));
    const out = execFileSync("sh", ["-c", green.STAT_SCRIPT, "preview-green", file]).toString().trim().split(/\s+/);
    assert.equal(Number(out[0]), 1500);
    assert.ok(Number.isFinite(Number(out[1])), "an epoch mtime comes with the size");
    let status = 0;
    try { execFileSync("sh", ["-c", green.STAT_SCRIPT, "preview-green", join(dir, "nope.png")]); } catch (error) { status = error.status; }
    assert.equal(status, 44);
  });
});

test("the join script assembles the parts in order, renames in the same call, and cleans up", () => {
  return withTempDir(async dir => {
    const bytes = zeros(100);
    for (let i = 0; i < bytes.length; i++) bytes[i] = (i * 3 + 1) & 255;
    const b64 = green.encodeBase64(bytes);
    const plan = green.partPlan(b64.length, 40);   // three parts, on purpose
    for (let i = 0; i < plan.length; i++) {
      await writeFile(join(dir, green.partName("k1", i)), b64.slice(plan[i].start, plan[i].start + plan[i].count));
    }
    const out = execFileSync("sh",
      ["-c", green.JOIN_SCRIPT, "preview-green", dir, "k1", "png", String(plan.length)]).toString();
    assert.equal(out, "");
    const final = await (await import("fs/promises")).readFile(join(dir, "k1.png"));
    assert.deepEqual(new Uint8Array(final), bytes, "the decoded bytes land in one file");
    for (let i = 0; i < plan.length; i++) {
      await assert.rejects(fsStat(join(dir, green.partName("k1", i))), "the parts are gone");
    }
    await assert.rejects(fsStat(join(dir, "k1.png.tmp")), "no tmp file is left behind");
    await assert.rejects(fsStat(join(dir, "k1.tmp")), "no joined base64 is left behind");
  });
});

test("the join script refuses a bad part with exit 70 and never leaves a half file", () => {
  return withTempDir(async dir => {
    const b64 = green.encodeBase64(zeros(20));
    await writeFile(join(dir, green.partName("k2", 0)), b64);
    await writeFile(join(dir, green.partName("k2", 1)), "not base64 at all!?");
    let status = 0, stderr = "";
    try {
      execFileSync("sh", ["-c", green.JOIN_SCRIPT, "preview-green", dir, "k2", "png", "2"], { stdio: ["ignore", "pipe", "pipe"] });
    } catch (error) { status = error.status; stderr = error.stderr.toString(); }
    assert.equal(status, 70, "a failed decode is exit 70, its own case");
    await assert.rejects(fsStat(join(dir, "k2.png")), "the target name never appears half-written");
    await assert.rejects(fsStat(join(dir, "k2.png.tmp")));
    await assert.rejects(fsStat(join(dir, "k2.tmp")));
    // A missing part is the same refusal.
    let status2 = 0;
    try {
      execFileSync("sh", ["-c", green.JOIN_SCRIPT, "preview-green", dir, "k3", "png", "2"], { stdio: ["ignore", "pipe", "pipe"] });
    } catch (error) { status2 = error.status; stderr = error.stderr.toString(); }
    assert.equal(status2, 70, "a missing part is exit 70 too");
    await assert.rejects(fsStat(join(dir, "k3.png")));
  });
});

test("the listing script answers name, size and epoch mtime, and an empty folder is a success", () => {
  return withTempDir(async dir => {
    const cache = join(dir, "cache");
    await (await import("fs/promises")).mkdir(cache);
    const a = join(cache, "a.png");
    const b = join(cache, "b.webp");
    await writeFile(a, zeros(100));
    await writeFile(b, zeros(2000));
    await utimes(a, new Date(1_000_000_000_000), new Date(1_700_000_000_000));
    const out = execFileSync("sh", ["-c", green.LIST_SCRIPT, "preview-green", cache]).toString();
    const entries = green.parseListing(out);
    assert.deepEqual(entries.map(e => e.name).sort(), ["a.png", "b.webp"]);
    const byName = Object.fromEntries(entries.map(e => [e.name, e]));
    assert.equal(byName["a.png"].size, 100);
    assert.equal(byName["b.webp"].size, 2000);
    assert.ok(Math.abs(byName["a.png"].time - 1_700_000_000) <= 2, "epoch seconds, close to the set mtime");
    // Only files, not the folder's subdirectories.
    await (await import("fs/promises")).mkdir(join(cache, "subdir"));
    const again = green.parseListing(execFileSync("sh", ["-c", green.LIST_SCRIPT, "preview-green", cache]).toString());
    assert.deepEqual(again.map(e => e.name).sort(), ["a.png", "b.webp"]);
    // A missing folder is an empty success, not an error.
    const empty = execFileSync("sh", ["-c", green.LIST_SCRIPT, "preview-green", join(dir, "nope")]).toString();
    assert.equal(empty, "");
  });
});

test("the mkdir and removal scripts do their one job", () => {
  return withTempDir(async dir => {
    const deep = join(dir, "one", "two", "cache");
    execFileSync("sh", ["-c", green.MKDIR_SCRIPT, "preview-green", deep]);
    const info = await fsStat(deep);
    assert.equal(info.isDirectory(), true);
    await writeFile(join(deep, "k.000.b64"), "keep? no");
    await writeFile(join(deep, "k.001.b64"), "keep? no");
    await writeFile(join(deep, "keep.png"), "keep");
    execFileSync("sh", ["-c", green.RM_SCRIPT, "preview-green", deep, "k.000.b64", "k.001.b64"]);
    await assert.rejects(fsStat(join(deep, "k.000.b64")));
    await assert.rejects(fsStat(join(deep, "k.001.b64")));
    assert.equal((await fsStat(join(deep, "keep.png"))).isFile(), true, "the picture survives");
  });
});

// Temp state stays out of the worktree: every scratch directory here is made
// in the system temp dir and removed before the test ends.
async function withTempDir(fn) {
  const dir = await mkdtemp(join(tmpdir(), "preview-green-shell-"));
  try {
    await fn(dir);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
}


// The live app refused two module mistakes before this landed: `node:*` does
// not resolve in Herdr's sandbox, and `TextView` is exported by `gpui-base` on
// the shipped build, not by `gpui-kit` (the typings move it in a later
// version). Both are one line away from a mod that does not load at all, so
// they are pinned here against the source text.
const namesIn = (module) => {
  const found = new RegExp(`^import \\{([^}]+)\\} from "${module}";$`, "m").exec(source);
  assert.ok(found, `main.js imports from ${module}`);
  return found[1].split(",").map((name) => name.trim()).filter(Boolean);
};

test("the kit imports live in the modules the host exports them from", () => {
  assert.deepEqual(namesIn("gpui-kit"), ["View", "div", "image"]);
  const base = namesIn("gpui-base");
  for (const name of ["v_flex", "h_flex", "Editor", "EditorState", "TextView"]) {
    assert.ok(base.includes(name), `${name} comes from gpui-base`);
  }
  assert.ok(!namesIn("gpui-kit").includes("TextView"), "gpui-kit does not export TextView");
});

test("the shipped mod imports no Node module and names no byte wrapper", () => {
  assert.ok(!/from "node:/.test(source), "no node: specifier");
  assert.ok(!/\bBuffer\b/.test(source), "no Buffer");
  assert.ok(!/\brequire\(/.test(source), "no require()");
  assert.ok(/from "herdr";/.test(source), "the herdr API is the one it talks to");
});
