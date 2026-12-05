// Excerpt of the `better-files` mod's views/viewer.js — munza/herdr-mods,
// Apache-2.0, mod version 1.7.0. This is NOT the whole upstream file (which is
// downloaded and never vendored here): only the two anchor regions that
// refresh-mod-clones.py patches are kept, with the code between and around
// them elided. Both anchor strings are verified unique in upstream 1.7.0.
import { TextButton, div, icon, v_flex } from "gpui-kit";
import { readTextFile, setShared, shared, theme, window } from "herdr";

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
