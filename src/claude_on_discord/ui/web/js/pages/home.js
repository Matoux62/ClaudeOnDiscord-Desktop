import { state } from "../api.js";
import { h } from "../dom.js";
import { syncIntercepts } from "../widgets.js";

export function mount(root) {
  const pending = h("div", { class: "stack" });
  const welcome = h("div", { class: "welcome" },
    h("img", { src: "app.png", alt: "", width: 96, height: 96 }),
    h("h1", {}, "Claude on Discord"),
    h("p", { class: "muted" }, "Your Claude-powered Discord bot."));
  root.append(welcome, h("div", { class: "page", hidden: true }, h("header", { class: "page-head" }, h("h1", {}, "Replies to review")), pending));

  function draw() {
    syncIntercepts(pending, state.intercepts);
    welcome.hidden = state.intercepts.length > 0;
    pending.parentElement.hidden = !state.intercepts.length;
  }

  draw();
  return { on: (kind) => { if (kind.startsWith("intercept")) draw(); } };
}
