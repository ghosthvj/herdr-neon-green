import { View, div } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
import { focused, shared, spaces, terminals, theme } from "herdr";
import { ACTIVITY_KEY, focusedActivity } from "./model.js";

export default class Activity extends View {
  render() {
    const t = theme();
    const machine = spaces().find(space => space.active)?.machine;
    const record = focusedActivity(shared(ACTIVITY_KEY), machine, focused(), terminals());
    const title = (text) => div().text_size(12).font_semibold().text_color(t.foreground).child(text);
    const detail = (text) => div().text_size(12).text_color(t.muted).child(text);
    const section = (label, value) => v_flex().gap(5).child(title(label)).child(detail(value));
    const body = v_flex().px(14).py(12).gap(14);
    if (!record) {
      body.child(detail("Focus a remote Gentle Shell session to see its activity."));
    } else {
      const helpers = section("Subagents", `${record.active} active`);
      for (const { name, state, step } of record.items) {
        helpers.child(h_flex().gap(8).items_center()
          .child(div().flex_1().min_w(0).truncate().child(name))
          .child(detail(state))
          .when(Boolean(step && step !== state && !(state === "running" && step === "starting")), row => row.child(detail(step))));
      }
      body.child(helpers)
        .child(section("Todo", `${record.todos?.done ?? 0} / ${record.todos?.total ?? 0} done`))
        .child(section("Jobs", `${record.jobs?.running ?? 0} running · ${record.jobs?.recent ?? 0} recent`));
    }
    return v_flex().id("activity-green").size_full().min_h(0).rounded(10).overflow_hidden()
      .bg(t.background).border_1().border_color(t.border).text_color(t.foreground)
      .child(h_flex().h(42).px(14).items_center().flex_none().border_b(1).border_color(t.border).child(title("Activity")))
      .child(v_flex().id("activity-scroll").flex_1().min_h(0).overflow_y_scrollbar().mode("always").child(body));
  }
}
