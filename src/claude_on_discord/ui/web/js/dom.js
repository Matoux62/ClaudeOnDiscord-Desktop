import { state } from "./api.js";

const ICONS = {
  home: "M4 11 12 4l8 7v8a1 1 0 0 1-1 1h-4v-6H9v6H5a1 1 0 0 1-1-1z",
  chat: "M5 5h14a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1h-8l-5 4v-4H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z",
  send: "M4 12 20 4l-5 16-3-7z",
  reply: "M9 7 4 12l5 5M4 12h10a6 6 0 0 1 6 6",
  x: "M6 6l12 12M18 6 6 18",
  trash: "M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13",
  spark: "M12 3l2 7 7 2-7 2-2 7-2-7-7-2 7-2z",
  bot: "M6 9h12a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-8a1 1 0 0 1 1-1zM12 9V5M9.5 13.5v1M14.5 13.5v1",
  hash: "M9 4 7 20M17 4l-2 16M4 9h16M4 15h16",
  prompt: "M5 19h14M6 15l9.5-9.5 3 3L9 18H6z",
  copy: "M9 9h10v11H9zM5 15V4h10",
  chart: "M5 20V10M12 20V4M19 20v-7",
  activity: "M3 12h4l3-8 4 16 3-8h4",
  info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v5M12 8h.01",
  settings: "M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4",
  key: "M14.5 13.5a4.5 4.5 0 1 0-4-4L4 16v4h4v-2h2v-2h2zM16 8h.01",
  plus: "M12 5v14M5 12h14",
  external: "M14 5h5v5M19 5l-8 8M17 14v5H5V7h5",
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

export function button(label, onclick, { icon: name, kind = "", title } = {}) {
  const el = h("button", {
    class: `btn ${kind} ${label ? "" : "icon-only"}`, type: "button", title, "aria-label": label ? undefined : title,
    onclick: async () => {
      el.disabled = true;
      try {
        await onclick();
      } catch (e) {
        toast(e.message, "bad");
      } finally {
        el.disabled = false;
      }
    },
  }, name && icon(name), label);
  return el;
}

export function ask({ title, text, fields = [], confirm, danger = false }) {
  return new Promise((resolve) => {
    const inputs = fields.map((f) => h("input", {
      type: f.type || "text", value: f.value || "", placeholder: f.placeholder, maxlength: f.maxlength,
      autocomplete: "off", spellcheck: "false",
    }));
    let result = null;
    const dialog = h("dialog", { onclose: () => { dialog.remove(); resolve(result); } },
      h("form", {
        method: "dialog",
        onsubmit: () => { result = Object.fromEntries(fields.map((f, i) => [f.name, inputs[i].value])); },
      },
      h("h2", {}, title),
      text && h("p", { class: "muted" }, text),
      fields.map((f, i) => h("label", { class: "field" }, h("span", {}, f.label), inputs[i])),
      h("div", { class: "actions" },
        h("button", { class: "btn quiet", type: "button", onclick: () => dialog.close() }, "Cancel"),
        h("button", { class: `btn ${danger ? "danger" : "primary"}`, type: "submit" }, confirm))));
    document.body.append(dialog);
    dialog.showModal();
    inputs[0]?.select();
  });
}

export const notice = (...children) => h("div", { class: "notice" }, icon("warn"), h("div", {}, children));

export function linkify(text) {
  return text.split(/(https?:\/\/[^\s<>]+)/g).map((part, i) =>
    i % 2 ? h("a", { href: part, target: "_blank", rel: "noreferrer" }, part) : part);
}

export const fmt = {
  time: (ts) => new Date(ts * 1000).toLocaleTimeString("en", { hour: "2-digit", minute: "2-digit", hour12: false }),
  dateTime: (ts) => {
    const d = new Date(ts * 1000);
    if (d.toDateString() === new Date().toDateString()) return fmt.time(ts);
    return `${d.toLocaleDateString("en", { day: "numeric", month: "short" })}, ${fmt.time(ts)}`;
  },
  day: (iso, long = false) => new Date(`${iso}T12:00`).toLocaleDateString("en",
    long ? { weekday: "long", day: "numeric", month: "long" } : { day: "numeric", month: "short" }),
  model: (id) => state.models.find((m) => m.id === id)?.label
    ?? id.replace(/^claude-/, "").replace(/-(\d+)-(\d+)$/, " $1.$2").replace(/^./, (c) => c.toUpperCase()),
  seconds: (s) => `${s.toFixed(1)} s`,
  int: (n) => Math.round(n).toLocaleString("en"),
  compact: (n) => (n < 10000 ? fmt.int(n)
    : new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 }).format(n)),
  // Most calls cost far less than a cent, so small amounts keep more digits.
  usd: (n) => {
    const digits = n === 0 || n >= 1 ? 2 : n >= 0.01 ? 3 : 5;
    return `$${n.toLocaleString("en", { minimumFractionDigits: 2, maximumFractionDigits: digits })}`;
  },
};

export function toggle(checked, onchange, label) {
  return h("input", {
    type: "checkbox", role: "switch", class: "switch", checked, "aria-label": label,
    onchange: async (e) => {
      const input = e.currentTarget;
      try {
        await onchange(input.checked);
      } catch (error) {
        input.checked = !input.checked;
        toast(error.message, "bad");
      }
    },
  });
}

export function segmented(options, value, onchange, label) {
  const root = h("div", { class: "segmented", role: "group", "aria-label": label });
  const select = (v) => {
    for (const b of root.children) b.setAttribute("aria-pressed", String(b.dataset.value === v));
  };
  for (const [v, text] of options) {
    root.append(h("button", {
      type: "button", "data-value": v,
      onclick: async () => {
        const previous = root.querySelector('[aria-pressed="true"]')?.dataset.value;
        select(v);
        try {
          await onchange(v);
        } catch (e) {
          select(previous);
          toast(e.message, "bad");
        }
      },
    }, text));
  }
  select(value);
  return root;
}
