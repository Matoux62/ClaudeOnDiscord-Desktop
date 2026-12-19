const ICONS = {
  home: "M4 11 12 4l8 7v8a1 1 0 0 1-1 1h-4v-6H9v6H5a1 1 0 0 1-1-1z",
  settings: "M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4",
  check: "M5 12.5 10 17 19 7",
  warn: "M12 4 2.5 20h19zM12 10v4M12 17h.01",
};

export function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const path = document.createElementNS(svg.namespaceURI, "path");
  path.setAttribute("d", ICONS[name]);
  for (const [k, v] of Object.entries({
    viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": 1.8,
    "stroke-linecap": "round", "stroke-linejoin": "round", class: "icon", "aria-hidden": "true",
  })) svg.setAttribute(k, v);
  svg.append(path);
  return svg;
}

export function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "value" || k === "checked") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}

export const setting = (title, help, control) =>
  h("div", { class: "setting" },
    h("div", {}, h("div", { class: "title" }, title), help && h("div", { class: "muted small" }, help)),
    h("div", { class: "control" }, control));

export function toast(text, kind = "ok") {
  const el = h("div", { class: `toast ${kind}` }, icon(kind === "ok" ? "check" : "warn"), h("div", {}, text));
  document.getElementById("toasts").append(el);
  setTimeout(() => el.remove(), kind === "ok" ? 3000 : 8000);
}
