// Node tests for the pure parts of editor-green's main.js: the extension →
// language map, the base64 encoder and the remote-write argv builder (run
// through a real sh, since that is the pipeline the machine-side save uses),
// the save decision, refusal messages, read-only reasons and the recents.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile, mkdtemp, writeFile, rm, stat, lstat } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { execFileSync } from "node:child_process";

// Host modules are replaced wholesale: `fake` stands in for herdr, gpui-kit
// and gpui-base, like tabs-green's titles.test.mjs does.
const source = (await readFile(new URL("./main.js", import.meta.url), "utf8"))
  .replace(/^import \{([^}]+)\} from "(?:herdr|gpui-kit|gpui-base)";$/gm, "const {$1} = fake;")
  .replace(/^export default class ([A-Za-z][A-Za-z0-9_]*)/m, "class $1")
  .replace(/^export /gm, "");
const { default: makeGreen } = await import(
  `data:text/javascript;base64,${Buffer.from(
    ["export default (fake) => {\n", source,
     "\nreturn { READ_LIMIT, RECENT_MAX, languageOf, syntaxColors, codeFont, readOnlyReason,",
     "savePlan, saveFailureMessage, utf8FromString, toBase64, remoteWriteArgv, recentList, REMOTE_LIMIT,",
     "rememberRecent, expandTilde, basenameOf, commandName, utf8FromString, editorProps };\n}"].join(""),
  ).toString("base64")}`
);
const green = makeGreen(new Proxy({}, { get: (_t, key) => key === "View" ? class {} : undefined }));
const { READ_LIMIT, RECENT_MAX, REMOTE_LIMIT, savePlan, saveFailureMessage, readOnlyReason, rememberRecent, recentList } = green;
const remoteLimitBytes = () => REMOTE_LIMIT;

test("extensions map to the editor's languages, unknown ones to plain text", () => {
  assert.equal(green.languageOf("/a/b/main.js"), "js");
  assert.equal(green.languageOf("app.mjs"), "js");
  assert.equal(green.languageOf("C:\\Repo\\mod.tsx"), "js");
  assert.equal(green.languageOf("pkg.json"), "json");
  assert.equal(green.languageOf("le résumé.py"), "py");
  assert.equal(green.languageOf("main.rs"), "rs");
  assert.equal(green.languageOf("a/b/server.go"), "go");
  assert.equal(green.languageOf("run.sh"), "sh");
  assert.equal(green.languageOf("h.css"), "css");
  assert.equal(green.languageOf("k.html"), "html");
  assert.equal(green.languageOf("notes.md"), "md");
  assert.equal(green.languageOf("server.toml"), "toml");
  assert.equal(green.languageOf("[test].yaml"), "yaml");
  assert.equal(green.languageOf("db.sql"), "sql");
  assert.equal(green.languageOf("main.c"), "c");
  assert.equal(green.languageOf("GridBox.cpp"), "cpp");
  assert.equal(green.languageOf("Makefile"), "text");
  assert.equal(green.languageOf("no.dot.two"), "text");
  assert.equal(green.languageOf("README"), "text");
});

test("base64 round-trips UTF-8 text, accents included", () => {
  const text = "café — ręka ☕ ünïcode 与汉字 وبيت";
  const b64 = green.toBase64(text);
  assert.equal(b64, Buffer.from(text, "utf8").toString("base64"));
  assert.equal(Buffer.from(atob(b64), "binary").toString("utf8"), text);
  // The fallback encoder without TextEncoder gives the same bytes.
  assert.equal(green.toBase64(text, green.utf8FromString(text)), b64);
});

test("base64 takes payloads past 100 kB in slices without overflowing the stack", () => {
  // 40 000 × "caféść " lands every BYTE_CHUNK boundary inside multi-byte runes.
  const text = "caféść ".repeat(40000);
  const b64 = green.toBase64(text);
  assert.equal(b64, Buffer.from(text, "utf8").toString("base64"));
  assert.equal(Buffer.from(atob(b64), "binary").toString("utf8"), text);
});

test("the remote write asks sh for base64 pieces into a mktemp file, mv -fed over the target", async () => {
  const text = "piąty łąka — مرحبا 与汉字".repeat(3000);   // > 100 kB across argv piece edges
  const dir = await mkdtemp(join(tmpdir(), "editor-green-test-"));
  const target = join(dir, "le résumé notes.md");
  try {
    const argv = green.remoteWriteArgv(target, text);
    assert.equal(argv[0], "-c");
    assert.ok(argv[1].includes("$target.tmp.XXXXXX"), "the mktemp file lands next to the target");
    assert.equal(argv[2], "editor-green");
    assert.equal(argv[3], target);
    for (const piece of argv.slice(4)) assert.ok(piece.length <= 131072, `argv piece of ${piece.length}`);
    execFileSync("sh", argv, { cwd: dir });
    const bytes = await readFile(target);
    assert.deepEqual(bytes, Buffer.from(text, "utf8"));
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test("the save decision routes local, remote, and refuses a stale or grown file", () => {
  assert.deepEqual(savePlan({ on: null, text: "a", expected: "a" }), { route: "local" });
  assert.deepEqual(savePlan({ on: "dev", text: "a", expected: "a", onDisk: "a" }), { route: "remote" });
  assert.deepEqual(savePlan({ on: "dev", text: "a", expected: "a", onDisk: "b" }),
    { route: "refuse", reason: "changed-on-disk" });
  assert.deepEqual(savePlan({ on: "dev", text: "a", expected: "a", onDisk: null }),
    { route: "refuse", reason: "changed-on-disk" });
  assert.deepEqual(savePlan({ on: "dev", text: "a", expected: null, onDisk: "a" }),
    { route: "refuse", reason: "changed-on-disk" });
  assert.deepEqual(savePlan({ on: "dev", text: "a", expected: "a", onDisk: null, readFailed: true }),
    { route: "refuse", reason: "cannot-read" });
  const grown = "x".repeat(READ_LIMIT + 1);
  assert.deepEqual(savePlan({ on: null, text: grown, expected: "a" }), { route: "refuse", reason: "too-large" });
  assert.deepEqual(savePlan({ on: "dev", text: grown, expected: "a", onDisk: "a" }),
    { route: "refuse", reason: "too-large" });
  assert.deepEqual(savePlan({ on: null, text: "x".repeat(READ_LIMIT), expected: null }), { route: "local" });
});

test("refusal messages spell the case out, not a generic failure", () => {
  const file = "/tmp/notes.md";
  const cases = {
    "changed-on-disk": "changed on disk",
    "local-refused": "changed on disk",
    "cannot-write": "could not be written",
    "cannot-read": "could not be re-checked",
    "too-large": "1 MiB",
  };
  for (const [reason, expected] of Object.entries(cases)) {
    const message = saveFailureMessage({ reason, file, on: "dev" });
    assert.equal(message.includes(file) || reason === "too-large", true, message);
    assert.ok(message.includes(expected), `${reason}: ${message}`);
  }
  const localMessage = saveFailureMessage({ reason: "local-refused", file, on: null });
  assert.equal(localMessage.includes("/tmp/notes.md"), true);
  const onMachine = saveFailureMessage({ reason: "cannot-write", file, on: "dev" });
  assert.equal(onMachine.includes("on dev"), true);
});

test("read-only reasons name the file's case, and editable text reasons nothing", () => {
  assert.equal(readOnlyReason({ text: "hello", failed: false }), null);
  assert.equal(readOnlyReason({ text: "", failed: false }), null);
  const missing = readOnlyReason({ text: null, failed: false });
  const failed = readOnlyReason({ text: null, failed: true });
  const binary = readOnlyReason({ text: "a\0b", failed: false });
  assert.ok(missing !== null && missing !== binary && missing !== failed, missing);
  assert.ok(failed.includes("1 MiB"), failed);
  assert.ok(binary.includes("binary"), binary);
});

test("the recents keep the newest first, without repeats, and strings come back as local paths", () => {
  const pushed = rememberRecent([{ file: "/a.md", on: null }, { file: "/b.rs", on: "dev" }], "/c.md", "dev");
  assert.deepEqual(pushed, [
    { file: "/c.md", on: "dev" }, { file: "/a.md", on: null }, { file: "/b.rs", on: "dev" },
  ]);
  // A fresh opening promotes it, without a repeat, and the cap holds.
  const many = pushed.concat(Array.from({ length: RECENT_MAX + 5 }, (_, i) => ({ file: `/n${i}.txt`, on: null })));
  const promoted = rememberRecent(many, "/n0.txt", null);
  assert.equal(promoted.length, RECENT_MAX);
  assert.equal(promoted[0].file, "/n0.txt");
  // Re-opening /c.md moves it to the top once, not twice.
  const again = rememberRecent(many, "/c.md", "dev");
  assert.equal(again[0].file, "/c.md");
  assert.equal(again.filter(e => e.file === "/c.md").length, 1);
  assert.deepEqual(recentList(["/s.md", { file: "/o.md", on: "dev" }]), [{ file: "/s.md", on: null }, { file: "/o.md", on: "dev" }]);
});

test("paths expand ~ under home, and only a tilde at starting position", () => {
  assert.equal(green.expandTilde("~/notes.md", "/home/ana"), "/home/ana/notes.md");
  assert.equal(green.expandTilde("~", "/home/ana"), "/home/ana");
  assert.equal(green.expandTilde("~/team", undefined), "~/team");
  assert.equal(green.expandTilde("/tmp/x~file", "/home/ana"), "/tmp/x~file");
  assert.equal(green.expandTilde("repo/~x", "/home/ana"), "repo/~x");
  assert.equal(green.expandTilde("C:\\Users\\ana\\notes.md", "/home/ana"), "C:\\Users\\ana\\notes.md");
  assert.equal(green.basenameOf("/a/b/le résumé.md"), "le résumé.md");
  assert.equal(green.basenameOf("C:\\a\\b\\out.md"), "out.md");
});

test("the editor's token colors come from the theme", () => {
  const colors = green.syntaxColors({ ansi1: "#1", ansi2: "#2", ansi3: "#3", ansi4: "#4", ansi5: "#5", ansi6: "#6", foreground: "#f", muted: "#m", dim: "#d", accent: "#a" });
  assert.deepEqual(colors, {
    keyword: "#5", string: "#2", comment: "#d", function: "#4", type: "#3", number: "#1",
    constant: "#6", variable: "#f", operator: "#a", punctuation: "#m", boolean: "#1",
  });
  assert.equal(green.codeFont({ font_family: "JetBrains Mono" }), "JetBrains Mono");
  assert.equal(green.codeFont({ font: "JetBrains Mono" }), "JetBrains Mono");
  assert.equal(green.codeFont({}), undefined);
});

test("the remote write keeps the target's own mode instead of mktemp's 0600", async () => {
  // A saved script that stops being executable is a save that broke the repo.
  const dir = await mkdtemp(join(tmpdir(), "editor-green-mode-"));
  const target = join(dir, "run.sh");
  try {
    await writeFile(target, "old\n", { mode: 0o755 });
    execFileSync("sh", green.remoteWriteArgv(target, "echo hola\n"), { cwd: dir });
    assert.equal((await readFile(target, "utf8")), "echo hola\n");
    assert.equal((await stat(target)).mode & 0o777, 0o755);
    const fresh = join(dir, "fresh.md");
    execFileSync("sh", green.remoteWriteArgv(fresh, "nuevo\n"), { cwd: dir });
    assert.equal((await stat(fresh)).mode & 0o777, 0o644);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test("a remote save past the argv ceiling is refused with its own reason", () => {
  const big = "á".repeat(Math.ceil(remoteLimitBytes() / 2) + 1);   // two UTF-8 bytes each
  assert.deepEqual(savePlan({ on: "dev", text: big, expected: big, onDisk: big }),
    { route: "refuse", reason: "too-large-remote" });
  assert.match(saveFailureMessage({ reason: "too-large-remote", file: "/a.md", on: "dev" }), /360 KiB/);
  assert.deepEqual(savePlan({ on: "dev", text: "a", expected: "a", onDisk: "a" }), { route: "remote" });
});

test("every spelling a keys.json action may arrive in resolves to its command", () => {
  for (const spelling of ["save", "editor.save", "editor-green.save", "editor-green:save"]) {
    assert.equal(green.commandName(spelling), "save", spelling);
  }
  for (const spelling of ["reload", "editor.reload", "editor-green:reload", "editor-green.reload"]) {
    assert.equal(green.commandName(spelling), "reload", spelling);
  }
  assert.equal(green.commandName(null), "");
  assert.equal(green.commandName(""), "");
});

test("a symlinked target is written through, not replaced by a regular file", async () => {
  const dir = await mkdtemp(join(tmpdir(), "editor-green-link-"));
  try {
    const real = join(dir, "real.conf");
    const link = join(dir, "link.conf");
    await writeFile(real, "old\n", { mode: 0o640 });
    execFileSync("ln", ["-s", real, link]);
    execFileSync("sh", green.remoteWriteArgv(link, "nuevo\n"), { cwd: dir });
    assert.equal(await readFile(real, "utf8"), "nuevo\n", "the real file took the text");
    assert.ok((await lstat(link)).isSymbolicLink(), "the link is still a link");
    assert.equal((await stat(real)).mode & 0o777, 0o640);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test("the read limit counts UTF-8 bytes, so a file cannot save past what it loads", () => {
  // 600k accented characters: 600k JS characters, 1.2 MB on disk.
  const heavy = "á".repeat(600000);
  assert.deepEqual(savePlan({ on: null, text: heavy, expected: heavy }),
    { route: "refuse", reason: "too-large" });
  assert.equal(utf8Bytes(green, "á"), 2);
});

function utf8Bytes(mod, text) {
  return mod.utf8FromString(text).length;
}

test("props are found whatever shape the host hands over", () => {
  const want = { file: "/a/b.md", on: "dev-machine" };
  assert.deepEqual(green.editorProps({ file: "/a/b.md", on: "dev-machine" }), want);
  assert.deepEqual(green.editorProps('{"file":"/a/b.md","on":"dev-machine"}'), want);
  assert.deepEqual(green.editorProps({ mod: "editor-green", props: '{"file":"/a/b.md","on":"dev-machine"}' }), want);
  assert.deepEqual(green.editorProps({ props: { file: "/a/b.md", on: "dev-machine" } }), want);
  // A pane mod's props carry the pane and terminal: the file may sit one level in.
  assert.deepEqual(green.editorProps({ tab: "pane", target: { pane: "p1", terminal: "t1" }, file: "/a/b.md", on: "dev-machine" }), want);
  assert.deepEqual(green.editorProps({ tab: "pane", content: { props: { file: "/a/b.md", on: "dev-machine" } } }), want);
  // A tab opened with no file keeps the path field.
  assert.deepEqual(green.editorProps(undefined), { file: null, on: null });
  assert.deepEqual(green.editorProps({ file: "   " }), { file: null, on: null });
  assert.deepEqual(green.editorProps("not json"), { file: null, on: null });
  // `on` without a file still decides where a typed path lands.
  assert.deepEqual(green.editorProps({ on: "dev-machine" }), { file: null, on: "dev-machine" });
});

test("a missing file says which machine was looked at", () => {
  assert.match(green.readOnlyReason({ text: null, failed: false, on: "dev-machine" }),
    /not there on dev-machine/);
  assert.match(green.readOnlyReason({ text: null, failed: false }), /not there, so it opens read-only/);
});
