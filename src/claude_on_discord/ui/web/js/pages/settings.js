import { call, save, state } from "../api.js";
import { ask, button, h, notice, segmented, setting, toast, toggle } from "../dom.js";
import { THEMES, applyTheme, contrast, cssColor } from "../theme.js";
import { modelSelect } from "../widgets.js";

export function mount(root) {
  root.append(h("div", { class: "page" },
    h("header", { class: "page-head" }, h("h1", {}, "Settings")),
    appearance(),
    system(),
    bot(),
    data(),
    h("section", { class: "card" },
      h("h2", {}, `Version ${state.version}`),
      h("p", { class: "muted" },
        "Claude on Discord runs and controls a Claude-powered bot in your Discord text channels. MIT License."))));
}

function appearance() {
  const color = h("input", { type: "color", "aria-label": "Accent color", onchange: () => change({ accent: color.value }) });
  const reset = h("button", { class: "btn", type: "button", onclick: () => change({ accent: "" }) }, "Use theme color");
  const help = h("div", { class: "muted small" });
  const grid = h("div", { class: "themes" }, THEMES.map(([id, label]) => h("button", {
    class: "theme", type: "button", "data-theme": id, onclick: () => change({ theme: id }),
  }, h("span", { class: "sample", "aria-hidden": "true" }, h("i"), h("span", {}, h("b"), h("b"))), label)));

  async function change(changes) {
    try {
      await save(changes);
    } catch (e) {
      toast(e.message, "bad");
    }
    applyTheme();
    update();
  }

  function update() {
    const { theme, accent } = state.settings;
    for (const b of grid.children) b.setAttribute("aria-pressed", String(b.dataset.theme === theme));
    color.value = cssColor("--accent");
    reset.hidden = !accent;
    help.textContent = contrast(cssColor("--accent"), cssColor("--panel")) < 3
      ? "This color is hard to see on this theme." : "Used to highlight buttons and selected items.";
  }

  update();
  return h("section", { class: "card" }, h("h2", {}, "Theme"), grid,
    h("div", { class: "setting" },
      h("div", {}, h("div", { class: "title" }, "Accent color"), help),
      h("div", { class: "control" }, reset, color)));
}

const flag = (key, label) => toggle(state.settings[key], (on) => save({ [key]: on }), label);

function system() {
  return h("section", { class: "card list" },
    h("h2", {}, "Windows"),
    setting("Start with Windows", state.installed ? "The app starts hidden, near the clock." : "Only works in the installed app.",
      flag("autostart", "Start with Windows")),
    state.autostart_blocked && notice("Windows blocks this startup. Turn the app back on in Task Manager, Startup apps tab."),
    setting("Connect the bot when the app starts", null, flag("autoconnect", "Connect the bot when the app starts")),
    setting("Keep the bot running when the window is closed", "To really quit, right-click the icon near the clock.",
      flag("close_to_tray", "Keep the bot running when the window is closed")));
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
  const modelHint = h("div", { class: "muted small" });
  const showHint = () => { modelHint.textContent = state.models.find((m) => m.id === state.settings.claude_model).hint; };
  showHint();
  const count = h("output", { class: "count" }, String(state.settings.history_limit));
  const range = h("input", {
    type: "range", min: 1, max: 100, value: state.settings.history_limit, "aria-label": "Messages read",
    oninput: () => { count.textContent = range.value; },
    onchange: () => save({ history_limit: Number(range.value) }),
  });
  return h("section", { class: "card list" },
    h("h2", {}, "Bot"),
    setting("Bot name", "The name Claude goes by on your server.", name),
    setting("Reply when its name is written", "Even without an @mention, in the channels where it replies to mentions.",
      toggle(state.settings.reply_on_name, (on) => save({ reply_on_name: on }), "Reply when its name is written")),
    setting("Model", modelHint, modelSelect(showHint)),
    setting("Thinking", "More thinking gives better replies, but slower and more expensive ones.",
      segmented([["low", "Low"], ["medium", "Medium"], ["high", "High"]], state.settings.effort,
        (v) => save({ effort: v }), "Thinking")),
    setting("Messages read", "How many channel messages Claude reads before it replies.", [range, count]),
    setting("Review before sending", "Every reply waits for your approval, and you can edit it.",
      toggle(state.settings.intercept_replies, (on) => save({ intercept_replies: on }), "Review before sending")),
    setting("Timeouts", "Claude can mute someone who insults it for 1 or 5 minutes. The bot needs the \"Time out members\" permission.",
      toggle(state.settings.timeout_enabled, (on) => save({ timeout_enabled: on }), "Timeouts")));
}

function data() {
  return h("section", { class: "card list" },
    h("h2", {}, "Data"),
    setting("Bot memory", "Claude will ignore everything written before now. Nothing is deleted from Discord.",
      button("Clear memory", async () => {
        const ok = await ask({
          title: "Clear the bot's memory?", confirm: "Clear", danger: true,
          text: "Claude will ignore every message already written, its own included. This cannot be undone.",
        });
        if (!ok) return;
        state.settings = await call("reset_memory");
        toast("Memory cleared.");
      })),
    setting("Prompts and nicknames", "Copy them from the folder of the old ClaudeOnDiscord project.",
      button("Import a folder", async () => {
        const result = await call("import_folder");
        if (!result) return;
        state.prompts = result.prompts;
        toast(`Imported ${result.added_prompts} prompts and ${result.added_names} nicknames.`);
      })),
    setting("Usage history", "Resets the Usage page, including the amount counted toward the monthly limit.",
      button("Clear history", async () => {
        const ok = await ask({
          title: "Clear the usage history?", text: "The statistics will be lost.", confirm: "Clear", danger: true,
        });
        if (!ok) return;
        await call("clear_usage");
        toast("Usage history cleared.");
      })),
    setting("Data folder", h("span", { class: "selectable" }, state.data_dir),
      button("Open", () => call("open_data_folder"))));
}
