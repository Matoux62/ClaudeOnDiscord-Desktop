import { save, state } from "../api.js";
import { h, setting, toast } from "../dom.js";
import { THEMES, applyTheme } from "../theme.js";

export function mount(root) {
  root.append(h("div", { class: "page" },
    h("header", { class: "page-head" }, h("h1", {}, "Settings")),
    appearance(),
    bot(),
    h("section", { class: "card" },
      h("h2", {}, "About"),
      h("p", { class: "muted" },
        "Claude on Discord runs and controls a Claude-powered bot in your Discord text channels. MIT License."))));
}

function appearance() {
  const grid = h("div", { class: "themes" }, THEMES.map(([id, label]) => h("button", {
    class: "theme", type: "button", "data-theme": id, "aria-pressed": String(id === state.settings.theme),
    onclick: async () => {
      try {
        await save({ theme: id });
      } catch (e) {
        toast(e.message, "bad");
        return;
      }
      applyTheme();
      for (const b of grid.children) b.setAttribute("aria-pressed", String(b.dataset.theme === id));
    },
  }, h("span", { class: "sample", "aria-hidden": "true" }, h("i"), h("span", {}, h("b"), h("b"))), label)));
  return h("section", { class: "card" }, h("h2", {}, "Theme"), grid);
}

function bot() {
  const name = h("input", {
    type: "text", value: state.settings.bot_name, maxlength: 32, spellcheck: "false", "aria-label": "Bot name",
    onchange: async () => {
      try {
        await save({ bot_name: name.value });
        toast("Bot name saved.");
      } catch (e) {
        toast(e.message, "bad");
      }
      name.value = state.settings.bot_name;
    },
  });
  return h("section", { class: "card list" },
    h("h2", {}, "Bot"),
    setting("Bot name", "The name Claude goes by on your server.", name));
}
