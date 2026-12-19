import { ready, refresh } from "./api.js";
import { h, icon } from "./dom.js";
import { applyTheme } from "./theme.js";
import * as home from "./pages/home.js";
import * as keys from "./pages/keys.js";
import * as settings from "./pages/settings.js";

const PAGES = {
  home: ["Home", "home", home],
  keys: ["Keys", "key", keys],
  settings: ["Settings", "settings", settings],
};

const sidebar = document.getElementById("sidebar");
const root = document.getElementById("page");

function go(name) {
  root.replaceChildren();
  root.scrollTop = 0;
  PAGES[name][2].mount(root);
  for (const item of sidebar.querySelectorAll(".nav")) {
    if (item.dataset.page === name) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  }
}

await ready;
await refresh();
applyTheme();
sidebar.append(
  h("div", { class: "brand" }, h("img", { src: "app.png", alt: "" }), "Claude on Discord"),
  ...Object.entries(PAGES).map(([name, [label, iconName]]) =>
    h("button", { class: "nav", type: "button", "data-page": name, onclick: () => go(name) }, icon(iconName), label)),
);
go("home");
