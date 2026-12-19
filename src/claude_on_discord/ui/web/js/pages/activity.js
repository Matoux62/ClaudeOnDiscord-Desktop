import { state } from "../api.js";
import { h } from "../dom.js";
import { logLine } from "../widgets.js";

export function mount(root) {
  let onlyProblems = false;
  const body = h("div");
  root.append(h("div", { class: "page" },
    h("header", { class: "page-head" }, h("h1", { class: "grow" }, "Activity"),
      h("label", { class: "check" }, h("input", {
        type: "checkbox", onchange: (e) => { onlyProblems = e.target.checked; draw(); },
      }), "Only problems")),
    body));

  function draw() {
    const lines = state.logs.filter((l) => !onlyProblems || ["warn", "error"].includes(l.level)).reverse();
    body.replaceChildren(h("section", { class: "card" }, lines.length
      ? h("div", { class: "log" }, lines.map(logLine))
      : h("p", { class: "empty" }, onlyProblems ? "No problems." : "Nothing yet. What the bot does will show up here.")));
  }

  draw();
  return { on: (kind) => { if (kind === "log") draw(); } };
}
