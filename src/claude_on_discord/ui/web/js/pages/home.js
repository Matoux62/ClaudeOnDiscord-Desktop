import { call, save, state } from "../api.js";
import { go } from "../app.js";
import { button, fmt, h, icon, setting, toggle } from "../dom.js";
import { logLine, modelSelect, syncIntercepts } from "../widgets.js";

export function mount(root) {
  const setup = h("section", { class: "card" });
  const pending = h("div", { class: "stack" });
  const tiles = h("div", { class: "tiles" });
  const logs = h("div", { class: "log" });
  const { settings } = state;

  root.append(h("div", { class: "page" },
    h("header", { class: "page-head" }, h("h1", {}, "Home")),
    setup, pending, tiles,
    h("div", { class: "home-cols" },
      h("section", { class: "card" },
        h("div", { class: "row" }, h("h2", { class: "grow" }, "Latest activity"),
          button("See all", () => go("activity"), { kind: "quiet" })),
        logs),
      h("section", { class: "card list" },
        h("h2", {}, "Quick settings"),
        h("label", { class: "field" }, h("span", {}, "Model"), modelSelect()),
        setting("Review before sending", "Every reply waits for your approval.",
          toggle(settings.intercept_replies, (on) => save({ intercept_replies: on }), "Review before sending")),
        setting("Timeouts", "Claude can mute someone who insults it.",
          toggle(settings.timeout_enabled, (on) => save({ timeout_enabled: on }), "Timeouts"))))));

  function drawSetup() {
    const { credentials, guilds, status } = state;
    const steps = [
      ["Add the Discord bot token", credentials.discord, "Add", () => go("keys")],
      ["Add a Claude API key", credentials.active, "Add", () => go("keys")],
      ["Connect the bot", status.state === "online", "Connect", () => call("connect")],
      ["Invite the bot to a server", guilds.length > 0, "Invite", () => call("invite")],
      ["Choose a channel where it replies to mentions", state.settings.auto_channels.length > 0, "Choose", () => go("channels")],
    ];
    const next = steps.findIndex(([, done]) => !done);
    // Once everything is configured, a bot that is simply offline must not bring the setup back.
    setup.hidden = Boolean(steps[0][1] && steps[1][1] && steps[4][1]);
    setup.replaceChildren(h("h2", {}, "Get started"), ...steps.map(([title, done, label, action], i) =>
      h("div", { class: `step ${done ? "done" : ""}` },
        h("span", { class: "mark" }, done ? icon("check") : String(i + 1)),
        h("span", { class: "grow" }, title),
        i === next && button(label, action, { kind: "primary" }))));
  }

  async function drawTiles() {
    const { total, month_cost: month } = await call("usage", 1);
    const tile = (label, value) =>
      h("div", { class: "tile" }, h("div", { class: "muted small" }, label), h("div", { class: "value" }, value));
    tiles.replaceChildren(
      tile("Replies today", fmt.int(total.calls - total.errors)),
      tile("Estimated cost today", fmt.usd(total.cost)),
      tile("Estimated cost this month", fmt.usd(month)),
      tile("Average response time", total.seconds ? fmt.seconds(total.seconds) : "–"));
  }

  function drawLogs() {
    logs.replaceChildren(...state.logs.slice(-8).reverse().map(logLine));
    if (!state.logs.length) logs.append(h("p", { class: "empty" }, "Nothing yet. What the bot does will show up here."));
  }

  drawSetup();
  drawTiles();
  drawLogs();
  syncIntercepts(pending, state.intercepts);
  return {
    on(kind) {
      if (kind === "status" || kind === "guilds") drawSetup();
      else if (kind === "usage") drawTiles();
      else if (kind === "log") drawLogs();
      else if (kind.startsWith("intercept")) syncIntercepts(pending, state.intercepts);
    },
  };
}
