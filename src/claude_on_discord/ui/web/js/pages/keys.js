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
    const { discord, keys, active, legacy } = state.credentials;
    body.replaceChildren(...[
      legacy && h("section", { class: "card row" },
        h("div", { class: "grow" },
          h("h2", {}, "The old version is on this computer"),
          h("p", { class: "muted small" }, "Its Discord token and Claude API key can be copied here.")),
        button("Import", async () => {
          update(await call("import_credentials"));
          toast("Credentials imported.");
        }, { kind: "primary" })),
      h("section", { class: "card row" },
        h("div", { class: "grow" },
          h("h2", {}, "Discord bot"),
          h("p", { class: "muted small" }, discord
            ? `Token saved, ending in ${discord}`
            : "Find the token in the Developer Portal: your application, Bot tab, Reset Token.")),
        button("Developer Portal", () => call("open_link", "discord_portal"), { icon: "external", kind: "quiet" }),
        discord && button("Delete", removeToken, { kind: "quiet danger" }),
        button(discord ? "Replace" : "Add token", setToken, { kind: discord ? "" : "primary" })),
      h("section", { class: "card" },
        h("div", { class: "row" },
          h("div", { class: "grow" },
            h("h2", {}, "Claude API keys"),
            h("p", { class: "muted small" }, "The bot uses the active key. You can switch at any time.")),
          button("Claude Console", () => call("open_link", "claude_keys"), { icon: "external", kind: "quiet" }),
          button("Add key", addKey, { icon: "plus", kind: keys.length ? "" : "primary" })),
        keys.length
          ? h("div", { class: "list" }, keys.map((k) => keyRow(k, k.id === active)))
          : h("p", { class: "empty" }, "No key yet. Create one in the Claude Console, then paste it here.")),
      h("p", { class: "muted small" },
        "Secrets are kept in Windows Credential Manager. They are never written to a file or shown in full."),
    ].filter(Boolean));
  }

  const keyRow = (k, active) => h("div", { class: "row" },
    h("div", { class: "grow" },
      h("div", { class: "row" }, h("span", { class: "title ellipsis" }, k.label), active && h("span", { class: "tag on" }, "Active")),
      h("div", { class: "muted small" }, `${k.hint}, added on ${new Date(k.added * 1000).toLocaleDateString("en", { dateStyle: "medium" })}`)),
    !active && button("Use", async () => update(await call("activate_key", k.id))),
    button("Test", async () => { await call("check_key", k.id); toast(`"${k.label}" works.`); }, { kind: "quiet" }),
    button("Rename", () => renameKey(k), { kind: "quiet" }),
    button("Delete", () => removeKey(k), { kind: "quiet danger" }));

  async function addKey() {
    const answer = await ask({
      title: "Add a Claude API key", confirm: "Add",
      fields: [
        { name: "label", label: "Name", placeholder: "Personal, friends server…", maxlength: 40 },
        { name: "secret", label: "Key", type: "password", placeholder: "sk-ant-…" },
      ],
    });
    if (!answer) return;
    const known = new Set(state.credentials.keys.map((k) => k.id));
    update(await call("add_key", answer.label, answer.secret));
    const added = state.credentials.keys.find((k) => !known.has(k.id));
    try {
      await call("check_key", added.id);
    } catch (e) {
      throw new Error(`Key added, but the test failed. ${e.message}`);
    }
    toast("Key added, it works.");
  }

  async function renameKey(k) {
    const answer = await ask({
      title: "Rename the key", fields: [{ name: "label", label: "Name", value: k.label, maxlength: 40 }], confirm: "Rename",
    });
    if (answer) update(await call("rename_key", k.id, answer.label));
  }

  async function removeKey(k) {
    const ok = await ask({
      title: `Delete "${k.label}"?`, confirm: "Delete", danger: true,
      text: "The key is removed from this computer. To disable it everywhere, revoke it in the Claude Console.",
    });
    if (ok) update(await call("delete_key", k.id));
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
