// Excerpt of the `better-files` mod's views/viewer.js — munza/herdr-mods,
// Apache-2.0, mod version 1.5.1. This is the shape the user's install had when
// the old exact-name-list import rule refused to patch it: its import of
// "herdr" lists appHome, exec, focused, layout, panes, readTextFile, setShared,
// shared and theme — no `window`. This is NOT the whole upstream file (which is
// downloaded and never vendored here): only the regions that
// refresh-mod-clones.py touches are kept, with the code between and around
// them elided. The Edit-button anchor is the upstream one.
import { TextButton, div, icon, v_flex } from "gpui-kit";
import { appHome, exec, focused, layout, panes, readTextFile, setShared, shared, theme } from "herdr";

const baseName = (path) => path.split("/").pop() ?? path;

export default class Viewer extends View {
  viewerEntry() {
    return this.entries.find((entry) => entry.id === this.shown); // elided upstream
  }

  // The centre pane shows a read-only preview of the file the tree was clicked
  // on; that click handler is upstream's and the refresher leaves it untouched.
  // The Edit button the refresher adds below opens the same file in the
  // editor-green mod in a new tab, on the machine the file lives on.
  viewerActions() {
    const file = this.viewerFile;
    const editors = [];
    return v_flex()
      .child(icon("external-link", 14, t.muted).on_click(() => run("files.preview", { path: file.path })))
      .child(div().flex_1())
      .when(editors.length > 0, (el) =>
        el.child(div().text_color(t.dim).child("opens with an editor")));
  }
}
