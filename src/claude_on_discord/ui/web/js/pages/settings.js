import { h } from "../dom.js";

export function mount(root) {
  root.append(h("div", { class: "page" },
    h("header", { class: "page-head" }, h("h1", {}, "Settings")),
    h("section", { class: "card" },
      h("h2", {}, "About"),
      h("p", { class: "muted" },
        "Claude on Discord runs and controls a Claude-powered bot in your Discord text channels. MIT License."))));
}
