// The file editor as its own tab: one file, edited in place, saved with a
// concurrency check — locally through writeTextFile, or on the machine the
// space lives on through exec, because no file API writes with `on` and exec
// has no stdin. The remote text rides argv as base64 into a mktemp file next
// to the target that mv -f puts in place. The base64 is taken in measured
// chunks: `btoa(String.fromCharCode(...bytes))` overflows the stack on
// anything large, and Linux caps a single argv string at 128 KiB.
//
// How a tab is opened (the shell and any mod can do the same with run()):
//
//   herdr-app do tab.new '{"mod":"editor-green","props":{"file":"/abs/path"}}'
//   herdr-app do tab.new '{"mod":"editor-green","props":{"file":"/abs/path","on":"dev-machine"}}'
//
// `on` is the space's machine (hc machine ls names them); null/absent means
// this computer. The tab is named after the file. With no file in props the
// mod shows a path field: typing one and submitting opens it on a tab of its
// own (tab.new again, same props from the field), landing on the machine this
// tab lives in — an "on" in props wins when it was set. The last paths are
// kept in shared("editor.recent") so a fresh tab can reopen one with a click.
//
// Keys are not set by the mod; Herdr takes shortcuts from the app's keys.json
// only. The section this mod expects there is
//
//   "mod:editor-green": { "ctrl-s": "editor-green.save", "ctrl-r": "editor-green.reload" }
//
// with "cmd-s" / "cmd-r" beside them on macOS. The action must be
// `<mod>.<command>`: keys.json rejects a bare "save" with `unknown action`, so
// the prefix carries the mod's folder name. `commandName` keeps the part after
// the last "." or ":", so what reaches nextCommand() ("save" or the whole
// "editor-green.save") lands on the same handler. As a second route the elements also
// dispatch actions: the wrapper carries cx.focus_handle(), track_focus,
// key_context "EditorGreen" and on_action("editor.save"/"editor.reload"),
// harmless if that route never fires (Editor.new returns a bare element that
// cannot take key handlers). Neither route has been observed in a running
// app yet: `herdr-app check` and one real Ctrl+S settle it.
// `reload` discards local changes on purpose and re-reads the file, which is
// the way out of a refused save.
//
// Read-only is a state, not a failure: a file that could not be read
// (missing, unreadable, or past the 1 MiB readTextFile limit) or contains a
// NUL byte opens with the reason on screen instead of an editor. A machine
// with no sh (Windows hosts) answers the remote save with "could not write".
import { View, div } from "gpui-kit";
import { v_flex, h_flex, Input, InputState, Editor, EditorState } from "gpui-base";
import { props, readTextFile, writeTextFile, exec, notify, run, home, shared, setShared, nextCommand, spaces, theme, settings, window } from "herdr";

// ----- Shared constants and pure helpers; the node tests beside this file
// ----- call them without a running Herdr.

// A file bigger than this is refused on save too, not only for reading: the
// editor could not load it back. Counted in UTF-8 bytes, which is what
// readTextFile's 1 MiB cap measures — a 600k-character file of accents is
// 1.2 MB on disk and would save but never load again.
export const READ_LIMIT = 1024 * 1024;

// How many paths shared("editor.recent") keeps.
export const RECENT_MAX = 20;

// A remote save travels as base64 in argv, and the kernel caps both a single
// argument (128 KiB on Linux) and the whole list (ARG_MAX, 2 MiB on Linux and
// as low as 256 KiB on older macOS). 360 KiB of UTF-8 keeps the encoded payload
// near 480 KiB: comfortable on Linux, unproven on a host with the old 256 KiB
// ARG_MAX, where the save fails with an error and the file is left untouched.
export const REMOTE_LIMIT = 360 * 1024;

// Extension → the editor's language: the common ones; anything else opens as
// plain text. The earlier spellings pass through (ts etc. have their own files).
const LANGUAGES = {
  js: "js", mjs: "js", cjs: "js", jsx: "js", ts: "js", tsx: "js", mts: "js", cts: "js",
  json: "json", jsonc: "json",
  py: "py", rs: "rs", go: "go",
  sh: "sh", bash: "sh", zsh: "sh",
  css: "css", html: "html", htm: "html",
  md: "md", mdx: "md",
  toml: "toml", yaml: "yaml", yml: "yaml", sql: "sql",
  c: "c", h: "c", cpp: "cpp", cc: "cpp", cxx: "cpp", hpp: "cpp",
};

export function languageOf(file) {
  const ext = (file.split(/[\\/]/).pop() ?? "").split(".").pop().toLowerCase();
  return LANGUAGES[ext] ?? "text";
}

// The editor's token colors out of the theme, so a theme switch follows. The
// names are the EditorState syntax keys; `theme()` gives the semantic colors
// and the ansi ramp.
export function syntaxColors(t) {
  return {
    keyword: t.ansi5, string: t.ansi2, comment: t.dim, function: t.ansi4,
    type: t.ansi3, number: t.ansi1, constant: t.ansi6, variable: t.foreground,
    operator: t.accent, punctuation: t.muted, boolean: t.ansi1,
  };
}

// The mono face from settings: the app's `font` (or an older `font_family`).
// Undefined falls back to the theme's mono face inside the editor.
export function codeFont(prefs) {
  return prefs?.font_family || prefs?.font || undefined;
}

// The reason a file opens read-only instead of an editor, spelled out for the
// bar; null means editable. `text === null` is readTextFile's "absent";
// `failed` covers a rejection (over the 1 MiB limit, unreachable machine).
export function readOnlyReason({ text, failed, on = null }) {
  if (failed) return "This file could not be read — it is missing, unreadable, or over the 1 MiB read limit, so it opens read-only";
  if (text === null) return `This file is not there${on ? ` on ${on}` : ""}, so it opens read-only`;
  if (text.includes("\0")) return "This file is binary — NUL bytes make no text to edit, so it opens read-only";
  return null;
}

// The save decision: local when the file is on this machine (writeTextFile
// compares `expected` itself), remote when it is not, and a refusal —
// with a reason the message spells out — when the file on disk is no longer
// the text loaded or the size left the editor's reach. `onDisk` is the remote
// re-read (null: the file vanished there); `readFailed` a failed re-read.
export function savePlan({ on, text, expected, onDisk, readFailed }) {
  if (typeof text !== "string" || utf8FromText(text).length > READ_LIMIT) return { route: "refuse", reason: "too-large" };
  if (on) {
    if (utf8FromText(text).length > REMOTE_LIMIT) return { route: "refuse", reason: "too-large-remote" };
    if (readFailed) return { route: "refuse", reason: "cannot-read" };
    if (onDisk !== expected) return { route: "refuse", reason: "changed-on-disk" };
    return { route: "remote" };
  }
  return { route: "local" };
}

// The body of the refusal/error toast; the case it names is what happened.
export function saveFailureMessage({ reason, file, on }) {
  const where = on ? ` on ${on}` : "";
  switch (reason) {
    case "changed-on-disk": return `${file}${where} changed on disk since it was loaded. Reload it to see the current text, then re-apply your edits`;
    case "local-refused": return `${file} changed on disk since it was loaded (or the write was refused). Reload it to see the current text`;
    case "cannot-write": return `${file}${where} could not be written. The file on disk is untouched`;
    case "cannot-read": return `${file}${where} could not be re-checked against the disk, so the save was not attempted`;
    case "too-large": return `${file} grew past the 1 MiB the editor loads back — it cannot be saved here`;
    case "too-large-remote": return `${file}${where} is larger than the 360 KiB a save can carry over the connection — it was not written`;
    default: return `${file} was not saved`;
  }
}

// UTF-8 as bytes without depending on TextEncoder, for any JS runtime.
// Only the %XX sequences can reach past 127 in the encoded form.
export function utf8FromString(text) {
  const latin = encodeURIComponent(text).replace(/%[0-9A-Fa-f]{2}/g, hex => String.fromCharCode(parseInt(hex.slice(1), 16)));
  const bytes = new Uint8Array(latin.length);
  for (let i = 0; i < latin.length; i++) bytes[i] = latin.charCodeAt(i);
  return bytes;
}

function utf8FromText(text) {
  if (typeof TextEncoder === "undefined") return utf8FromString(text);
  return new TextEncoder().encode(text);
}

// base64 of the whole text in byte slices near 32 KiB, so String.fromCharCode
// never takes a whole file at once (the `...bytes` spread overflows the stack
// on anything large). Chunks after the UTF-8 encoding are safe to split, but
// only on a multiple of 3 bytes: a shorter tail would carry its '=' padding
// into the middle of the joined string.
const BYTE_CHUNK = 10922 * 3;
export function toBase64(text, bytes = utf8FromText(text)) {
  let out = "";
  for (let i = 0; i < bytes.length; i += BYTE_CHUNK) {
    const chars = new Array(Math.min(BYTE_CHUNK, bytes.length - i));
    for (let j = 0; j < chars.length; j++) chars[j] = String.fromCharCode(bytes[i + j]);
    out += btoa(chars.join(""));
  }
  return out;
}

// exec("sh", these argv, { on }) writes `text` into `file` on the other
// machine: `printf "%s" "$@"` joins the base64 pieces, base64 decodes them
// into a mktemp file next to the target, and mv -f replaces the target in one
// atomic rename. No stdin is involved. Pieces stay under 96 KiB so every
// argv string sits well under Linux's 128 KiB cap. Older macOS spell decode
// as -D; the script tries both.
const ARGV_CHUNK = 96 * 1024;
// mktemp makes the file 0600, so the rename would drop the target's own mode:
// read it first (GNU and BSD stat spell it differently) and put it back, or a
// script saved here stops being executable.
const WRITE_SCRIPT = `target=$1; shift
while [ -L "$target" ]; do
  link=$(readlink "$target") || break
  case $link in /*) target=$link;; *) target=$(dirname "$target")/$link;; esac
done
mode=$(stat -c %a "$target" 2>/dev/null || stat -f %Lp "$target" 2>/dev/null) || mode=644
tmp=$(mktemp "$target.tmp.XXXXXX") || exit 70
if printf "%s" "$@" | base64 -d > "$tmp" 2>/dev/null || printf "%s" "$@" | base64 -D > "$tmp" 2>/dev/null; then
  chmod "$mode" "$tmp" 2>/dev/null
  mv -f "$tmp" "$target" || { rm -f "$tmp"; exit 70; }
else
  rm -f "$tmp"; exit 70
fi`;

export function remoteWriteArgv(file, text) {
  const b64 = toBase64(text);
  const chunks = [];
  for (let i = 0; i < b64.length; i += ARGV_CHUNK) chunks.push(b64.slice(i, i + ARGV_CHUNK));
  return ["-c", WRITE_SCRIPT, "editor-green", file, ...chunks];
}

// The paths shared("editor.recent") holds, as {file, on} — plain strings that
// an earlier writer left behind come back as local paths.
export function recentList(entries) {
  return (Array.isArray(entries) ? entries : [])
    .map(e => typeof e === "string" ? { file: e, on: null } : e)
    .filter(e => e && e.file);
}

// The next shared("editor.recent"): the newest first, capped, no repeats.
export function rememberRecent(entries, file, on) {
  const key = JSON.stringify([file, on ?? null]);
  const next = [{ file, on: on ?? null }];
  for (const e of recentList(entries)) if (JSON.stringify([e.file, e.on ?? null]) !== key) next.push(e);
  return next.slice(0, RECENT_MAX);
}

// The action a keys.json binding delivers. The two documents disagree — `run`
// hands `<command>` to nextCommand(), while nextCommand() itself documents
// `<mod>:<command>` — so the last segment decides: "save", "editor.save",
// "editor-green.save" and "editor-green:save" all mean save.
export function commandName(command) {
  const text = String(command ?? "");
  const cut = Math.max(text.lastIndexOf("."), text.lastIndexOf(":"));
  return cut >= 0 ? text.slice(cut + 1) : text;
}

// `~/…` and `~` under home; anything else passes through untouched.
export function expandTilde(path, base) {
  if (path === "~") return base ?? path;
  if (base && path.startsWith("~/")) return `${base}/${path.slice(2)}`;
  return path;
}

export function basenameOf(file) {
  return file.split(/[\\/]/).filter(Boolean).pop() || file;
}

function parseObject(text) {
  try {
    const value = JSON.parse(text);
    return value && typeof value === "object" ? value : {};
  } catch {
    return {};
  }
}

// The file and machine a tab was opened with. Herdr hands a mod its props
// through `props()`, not through init's first argument, and the shape differs by
// mount: flat `{file, on}`, a JSON string when the CLI took `{...}` positionally,
// or nested under `props`/`pane`. So this walks the object graph, nearest first,
// bounded, and takes the first `file` and `on` that are strings. No file means
// "no file": the tab shows its path field instead.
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

export default class EditorGreen extends View {
  init(_props, cx) {
    // `props()` is the runtime's own accessor; init's argument is kept as a
    // fallback for a host that hands the same object over directly.
    const { file, on } = editorProps(hostProps(_props));
    this.propsOn = on;
    this.file = null; this.target = null; this.editor = null; this.expected = null;
    this.reason = null; this.ready = false; this.dirty = false; this.saving = false;
    this.loadSeq = 0; this.propsSeen = false;
    // Retained state lives in init, never in render: the opener's path field
    // and a focus handle for the action route.
    this.path = InputState.new({ placeholder: "/absolute/path/of/a/file" });
    this.path.on("submit", (_event, cx) => this.openPath(cx));
    this.handle = cx.focus_handle();
    if (file) this.open(file, on ?? this.preferredOn(), cx);
    // The app delivers key commands (see the header); both spellings, forever,
    // so the section name and the folder name never have to agree.
    cx.spawn(async cx => {
      for (;;) {
        const command = commandName(await nextCommand());
        // A failed save must not end the loop: the next Ctrl+S has to arrive.
        try {
          if (command === "save") await this.save(cx);
          else if (command === "reload") await this.reload(cx);
        } catch (error) {
          notify({ title: "Editor", body: String(error), level: "error" });
        }
        cx.notify();
      }
    });
  }

  // Bounded cleanup: the retained text states go with the view.
  async close(_cx) {
    this.editor?.release(); this.editor = null;
    this.path?.release(); this.path = null;
  }

  // ----- Opening -----

  // Loads (or reloads) the one file, on its machine, and builds editor state
  // inside the spawn: never in render, and the previous state releases first.
  open(file, on, cx) {
    this.editor?.release(); this.editor = null;
    this.file = file; this.target = on ?? null;
    this.expected = null; this.reason = null;
    this.dirty = false; this.ready = false; this.saving = false;
    const token = ++this.loadSeq;
    cx.spawn(async cx => {
      let text, failed = false;
      try {
        text = await readTextFile(file, { on: this.target });
      } catch {
        failed = true;
      }
      if (token !== this.loadSeq) return;
      this.ready = true;
      this.reason = readOnlyReason({ text: failed ? undefined : text, failed, on: this.target });
      cx.notify();
      if (this.reason) return;                       // read-only: the reason shows instead of the editor
      const t = theme(), prefs = settings();
      this.editor = EditorState.new({
        language: languageOf(file),
        value: text,
        font_family: codeFont(prefs),
        line_numbers: true,
        folding: true,
        syntax: syntaxColors(t),
      });
      this.expected = text;                          // the disk text this editor started from
      this.editor.on("change", (_event, cx) => { this.dirty = true; cx.notify(); });
      cx.notify();
    });
  }

  // A typed path: remembered, then opened on a tab of its own.
  openPath(_cx) {
    const file = expandTilde(this.path.value().trim(), home());
    if (!file) return;
    const on = this.preferredOn();
    setShared("editor.recent", rememberRecent(shared("editor.recent"), file, on));
    this.launch(file, on);
  }

  // A recent row clicked: re-remembered (newest first) and opened again.
  openRecently(entry) {
    if (!entry?.file) return;
    setShared("editor.recent", rememberRecent(shared("editor.recent"), entry.file, entry.on ?? null));
    this.launch(entry.file, entry.on ?? null);
  }

  launch(file, on) {
    run("tab.new", { mod: "editor-green", props: { file, on }, name: basenameOf(file) });
  }

  // Where a typed path lands: an "on" from props wins; else the machine this
  // tab's space lives on; else this computer.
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

  // ----- Save and reload -----

  async save(cx) {
    if (this.saving) return;
    if (!this.editor) {
      // Read-only (or still loading): the visible reason says why already.
      if (this.file) notify({ title: "Read-only", body: this.reason ?? "This file has not finished loading", level: "warning" });
      return;
    }
    const file = this.file, on = this.target, text = this.editor.value();
    this.saving = true;
    cx.notify();
    try {
      // Remote save re-reads first: a file changed since the load refuses
      // instead of writing over it. Local saves lean on writeTextFile's own
      // `expected` check, which refuses a stale snapshot.
      let onDisk, readFailed = false;
      if (on) {
        try {
          onDisk = await readTextFile(file, { on });
        } catch {
          readFailed = true;
        }
      }
      const plan = savePlan({ on, text, expected: this.expected, onDisk: onDisk ?? null, readFailed });
      if (plan.route === "refuse") {
        notify({ title: "Not saved", body: saveFailureMessage({ reason: plan.reason, file, on }), level: "error" });
        return;                                      // dirty stays: the edits are still there
      }
      if (plan.route === "local") await writeTextFile(file, text, this.expected);
      else {
        const r = await exec("sh", remoteWriteArgv(file, text), { on });
        if (r.code !== 0) throw new Error(r.stderr || `sh exited ${r.code}`);
      }
      this.expected = text;
      // Edits typed while the save ran do not vanish: dirty stays when the
      // live text has already moved past the snapshot that was written.
      if (this.editor?.value() === text) this.dirty = false;
      notify({ title: "Saved", body: file, level: "success" });
    } catch {
      notify({ title: "Not saved", body: saveFailureMessage({ reason: on ? "cannot-write" : "local-refused", file, on }), level: "error" });
    } finally {
      this.saving = false;
      cx.notify();
    }
  }

  // Reload discards local changes on purpose — the way out of a refused save.
  reload(cx) {
    if (this.saving || !this.file) return;
    this.open(this.file, this.target, cx);
    notify({ title: "Reloaded", body: this.file, level: "info" });
  }

  // ----- Rendering -----

  chip(t, label, color) {
    return h_flex().flex_none().gap(5).items_center()
      .child(div().size(7).rounded(3.5).bg(color))
      .child(div().flex_none().text_size(11).text_color(t.muted).child(label));
  }

  bar(t) {
    return h_flex().id("editor-green-bar").h(42).flex_none().px(14).gap(8).items_center().border_b(1).border_color(t.border)
      .child(div().flex_none().font_semibold().child("Editor"))
      .when(Boolean(this.file), el => el
        .child(div().flex_1().min_w(0).truncate().text_size(12).text_color(t.muted)
          .child(this.target ? `${this.target} · ${this.file}` : this.file))
        .when(Boolean(this.reason), el => el.child(this.chip(t, "read-only", t.muted)))
        .when(this.saving, el => el.child(this.chip(t, "Saving…", t.working)))
        .when(Boolean(this.dirty) && !this.saving, el => el.child(this.chip(t, "unsaved changes", t.working))))
      .when(!this.file, el => el.child(div().flex_1()))
      .when(!this.file, el => el.child(this.chip(t, "no file", t.muted)));
  }

  body(t) {
    if (!this.file) return this.opener(t);
    if (!this.ready) return this.note(t, `Loading ${basenameOf(this.file)}…`);
    if (this.reason) return this.note(t, this.reason);
    return this.editor ? Editor.new(this.editor).flex_1().min_h(0) : this.note(t, "This file has nothing to show");
  }

  note(t, text) {
    return v_flex().id("editor-green-note").flex_1().min_h(0).items_center().justify_center().gap(6).p(10)
      .child(div().max_w(460).text_color(t.muted).text_size(12).child(text));
  }

  opener(t) {
    const recent = recentList(shared("editor.recent")).slice(0, RECENT_MAX);
    return v_flex().id("editor-green-open").flex_1().min_h(0).items_center().justify_center().gap(8).p(10)
      .child(div().text_size(14).font_semibold().child("Editor"))
      .child(div().max_w(460).text_color(t.dim).text_size(12)
        .child("Type a path and submit to open it on a tab of its own, or pick one of the recent files."))
      .child(div().text_size(11).text_color(t.muted)
        .child(this.target ? `paths open on ${this.target}` : this.preferredOn() ? `paths open on ${this.preferredOn()}` : "paths open on this computer"))
      .child(Input.new(this.path).id("editor-green-path").w(440))
      .when(recent.length > 0, el => el.child(this.recents(t, recent)));
  }

  recents(t, list) {
    return v_flex().id("editor-green-recents").w(440).gap(2)
      .child(div().pt(8).text_size(11).text_color(t.muted).child("Recent"))
      .children(list.map((entry, i) => h_flex().id(`editor-green-entry-${i}`).pl(10).pr(10).pt(4).pb(4).rounded(6).cursor_pointer()
        .hover(s => s.bg(t.hover)).on_click((_event, cx) => { this.openRecently(entry); cx.notify(); })
        .child(div().flex_1().min_w(0).truncate().text_size(12).child(entry.file))
        .when(Boolean(entry.on), el => el.child(div().flex_none().pl(10).text_size(11).text_color(t.accent).child(entry.on)))));
  }

  footer(t) {
    const mac = window()?.platform === "macos";
    const s = mac ? "⌘S" : "Ctrl+S", r = mac ? "⌘R" : "Ctrl+R";
    return h_flex().id("editor-green-foot").h(28).flex_none().px(14).gap(12).items_center().border_t(1).border_color(t.border).text_size(11).text_color(t.dim)
      .child(div().flex_none().child(`${s} save`))
      .child(div().flex_none().child(`${r} reload`))
      .child(div().flex_1())
      .child(div().flex_none().text_color(t.muted).child(this.target ? `saves on ${this.target}` : "saves on this computer"));
  }

  render(cx) {
    const t = theme();
    // A host that fills a tab's props only after the first init still gets the
    // file: one late look, once, and the load itself happens in open()'s spawn.
    if (!this.propsSeen) {
      this.propsSeen = true;
      const late = editorProps(hostProps(null));
      if (!this.file && late.file) this.open(late.file, late.on, cx);
      if (this.propsOn === null && late.on) this.propsOn = late.on;
    }
    // The wrapper carries the focus handle, the key context and the action
    // handlers: Editor.new() is a bare element and cannot take key handlers.
    // Harmless if this dispatch route never fires.
    return v_flex().id("editor-green").size_full().min_h(0).rounded(10).overflow_hidden().bg(t.background)
      .border_1().border_color(t.border).text_color(t.foreground).text_size(13)
      .track_focus(this.handle)
      .key_context("EditorGreen")
      .on_action("editor.save", (_event, cx) => this.save(cx))
      .on_action("editor-green.save", (_event, cx) => this.save(cx))
      .on_action("editor.reload", (_event, cx) => this.reload(cx))
      .on_action("editor-green.reload", (_event, cx) => this.reload(cx))
      .child(this.bar(t))
      .child(this.body(t))
      .child(this.footer(t));
  }
}
