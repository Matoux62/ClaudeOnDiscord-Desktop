import { h } from "../dom.js";

export function mount(root) {
  root.append(h("div", { class: "welcome" },
    h("img", { src: "app.png", alt: "", width: 96, height: 96 }),
    h("h1", {}, "Claude on Discord"),
    h("p", { class: "muted" }, "Your Claude-powered Discord bot.")));
}
