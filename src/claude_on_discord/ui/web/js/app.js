import { call, ready, refresh, state } from "./api.js";
import { button, h, icon, toast } from "./dom.js";
import { applyTheme } from "./theme.js";
import * as activity from "./pages/activity.js";
import * as channels from "./pages/channels.js";
import * as home from "./pages/home.js";
import * as keys from "./pages/keys.js";
import * as prompts from "./pages/prompts.js";
import * as settings from "./pages/settings.js";
import * as usage from "./pages/usage.js";

const PAGES = {
  home: ["Home", "home", home],
  channels: ["Channels", "chat", channels],
  prompts: ["Prompts", "prompt", prompts],
  usage: ["Usage", "chart", usage],
  activity: ["Activity", "activity", activity],
  keys: ["Keys", "key", keys],
  settings: ["Settings", "settings", settings],
};
const POLL_MS = 400;

const sidebar = document.getElementById("sidebar");
const root = document.getElementById("page");
const botCard = h("div", { class: "bot-card" });
const badge = h("span", { class: "badge", title: "Replies to review" });
let current = "home";
let mounted = null;

export function go(name) {
  mounted?.unmount?.();
  current = name;
  root.replaceChildren();
  root.scrollTop = 0;
  mounted = PAGES[name][2].mount(root) ?? null;
  for (const item of sidebar.querySelectorAll(".nav")) {
    if (item.dataset.page === name) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  }
}

function drawBadge() {
  badge.hidden = !state.intercepts.length;
  badge.textContent = String(state.intercepts.length);
}

function drawBot() {
  const { bot, state: status, text } = state.status;
  const label = status === "error" ? "Connection error" : text;
  botCard.replaceChildren(
    h("div", { class: "row" },
      h("img", { class: "avatar", src: bot?.avatar || "app.png", alt: "" }),
      h("div", { class: "grow" },
        h("div", { class: "name ellipsis" }, bot?.name || "Claude on Discord"),
        h("div", { class: "status", "data-state": status, title: text }, label))),
    ["off", "error"].includes(status)
      ? button("Connect", connect, { kind: "primary" })
      : button("Disconnect", () => call("disconnect")),
  );
}

async function connect() {
  if (!state.credentials.discord) go("keys");
  await call("connect");
}

async function poll() {
  try {
    const { seq, reset, events } = await call("poll", state.seq);
    if (reset) {
      await refresh();
      drawBot();
      drawBadge();
      go(current);
    } else {
      state.seq = seq;
    }
    for (const { kind, data } of events) {
      if (kind === "status") {
        state.status = data;
        drawBot();
      } else if (kind === "guilds") {
        state.guilds = data.guilds;
      } else if (kind === "log") {
        state.logs = [...state.logs.slice(-399), data];
        if (data.level === "error") toast(data.text, "bad");
      } else if (kind === "call") {
        state.calls.set(data.id, { ...state.calls.get(data.id), ...data });
        if (state.calls.size > 100) state.calls.delete(state.calls.keys().next().value);
      } else if (kind === "intercept") {
        state.intercepts = [...state.intercepts.filter((i) => i.id !== data.id), data];
        drawBadge();
      } else if (kind === "intercept_done") {
        state.intercepts = state.intercepts.filter((i) => i.id !== data.id);
        drawBadge();
      }
      mounted?.on?.(kind, data);
    }
  } catch (e) {
    console.error(e);
  }
  setTimeout(poll, POLL_MS);
}

await ready;
await refresh();
applyTheme();
drawBot();
sidebar.append(
  botCard,
  ...Object.entries(PAGES).map(([name, [label, iconName]]) =>
    h("button", { class: "nav", type: "button", "data-page": name, onclick: () => go(name) }, icon(iconName), label,
      name === "home" && badge)),
);
drawBadge();
go("home");
poll();
