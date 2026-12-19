import { ready, refresh } from "./api.js";
import { h, icon } from "./dom.js";
import * as home from "./pages/home.js";
import * as settings from "./pages/settings.js";

const PAGES = {
  home: ["Home", "home", home],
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

sidebar.append(
  h("div", { class: "brand" }, h("img", { src: "app.png", alt: "" }), "Claude on Discord"),
  ...Object.entries(PAGES).map(([name, [label, iconName]]) =>
    h("button", { class: "nav", type: "button", "data-page": name, onclick: () => go(name) }, icon(iconName), label)),
);
await ready;
await refresh();
go("home");
