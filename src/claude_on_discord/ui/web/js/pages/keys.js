import { call, state } from "../api.js";
import { ask, button, h, toast } from "../dom.js";

export function mount(root) {
  const body = h("div", { class: "stack" });
  root.append(h("div", { class: "page" }, h("header", { class: "page-head" }, h("h1", {}, "Keys")), body));

  function update(credentials) {
    state.credentials = credentials;
    draw();
  }

  function draw() {
    const { discord } = state.credentials;
    body.replaceChildren(
      h("section", { class: "card row" },
        h("div", { class: "grow" },
          h("h2", {}, "Discord bot"),
          h("p", { class: "muted small" }, discord
            ? `Token saved, ending in ${discord}`
            : "Find the token in the Developer Portal: your application, Bot tab, Reset Token.")),
        button("Developer Portal", () => call("open_link", "discord_portal"), { icon: "external", kind: "quiet" }),
        discord && button("Delete", removeToken, { kind: "quiet danger" }),
        button(discord ? "Replace" : "Add token", setToken, { kind: discord ? "" : "primary" })),
      h("p", { class: "muted small" },
        "Secrets are kept in Windows Credential Manager. They are never written to a file or shown in full."));
  }

  async function setToken() {
    const answer = await ask({
      title: "Discord bot token", fields: [{ name: "token", label: "Token", type: "password" }], confirm: "Save",
    });
    if (!answer) return;
    update(await call("set_discord_token", answer.token));
    toast("Token saved.");
  }

  async function removeToken() {
    const ok = await ask({
      title: "Delete the Discord token?", text: "The bot will go offline. You will need to paste the token again to connect it.",
      confirm: "Delete", danger: true,
    });
    if (ok) update(await call("delete_discord_token"));
  }

  draw();
}
