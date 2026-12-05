// Excerpt of the `better-files` mod's views/context-menu.js — munza/herdr-mods,
// Apache-2.0, mod version 1.7.0. This is NOT the whole upstream file (which is
// downloaded and never vendored here): only the anchor regions that
// refresh-mod-clones.py patches are kept, with the code between and around
// them elided. The open-tab entry anchor is verified unique in upstream 1.7.0,
// and the refresher's own menu-entry marker never appears in upstream text.
import { div, icon } from "gpui-kit";
import { shared, theme } from "herdr";

export default class FileMenu extends View {
  // One file row, opened by right click: `menuItems(target)` returns plain
  // object literals, one `run` per entry, with the file two lines above in
  // scope. The `edit` entry the refresher adds after `open-tab` opens the same
  // file in the editor-green mod; the entries upstream ships stay untouched.
  menuItems(target) {
    const file = { path: target.path, root: target.root, on: target.on };
    // Upstream indents the entries eight spaces (this excerpt normalises the
    // file's CRLF to LF, but keeps their indentation) — that exact line is the
    // anchor the refresher searches for, once.
    return [
        { id: "open-tab", label: "Open in new tab", run: (cx) => this.openInNewTab(file, cx) },
        { id: "copy-path", label: "Copy path", run: (cx) => this.copyPath(file, cx) },
    ];
  }
}
