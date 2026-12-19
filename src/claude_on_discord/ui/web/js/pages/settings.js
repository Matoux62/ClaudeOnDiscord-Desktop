import { save, state } from "../api.js";
import { h, setting, toast } from "../dom.js";

export function mount(root) {
  root.append(h("div", { class: "page" },
    h("header", { class: "page-head" }, h("h1", {}, "Settings")),
    bot(),
    h("section", { class: "card" },
      h("h2", {}, "About"),
      h("p", { class: "muted" },
        "Claude on Discord runs and controls a Claude-powered bot in your Discord text channels. MIT License."))));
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
