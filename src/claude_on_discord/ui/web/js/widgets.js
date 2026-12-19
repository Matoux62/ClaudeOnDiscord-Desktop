import { call } from "./api.js";
import { button, fmt, h, icon } from "./dom.js";

function interceptCard(item) {
  const area = h("textarea", {
    value: item.text, maxlength: 2000, "aria-label": "Claude's reply",
    onkeydown: (e) => { if (e.key === "Enter" && e.ctrlKey) send.click(); },
  });
  const keep = item.timeout && h("input", { type: "checkbox", checked: true });
  const send = button("Send", () => call("resolve_intercept", item.id, area.value, keep ? keep.checked : true), {
    kind: "primary", icon: "send", title: "Ctrl+Enter",
  });
  return h("section", { class: "intercept", "data-intercept": item.id },
    h("h2", {}, `Reply to review in #${item.channel_name}`),
    item.quote && h("div", { class: "quote" }, `${item.author}: ${item.quote}`),
    area,
    keep && h("label", { class: "check" }, keep, item.timeout),
    h("div", { class: "row" }, send,
      button("Original text", () => { area.value = item.text; }, { kind: "quiet" }),
      h("span", { class: "grow" }),
      button("Do not send", () => call("resolve_intercept", item.id, null), { kind: "quiet danger" })));
}

// Existing cards are kept as they are: redrawing them would lose the text being typed.
export function syncIntercepts(container, items) {
  const wanted = new Set(items.map((i) => String(i.id)));
  for (const el of [...container.children]) if (!wanted.has(el.dataset.intercept)) el.remove();
  const present = new Set([...container.children].map((el) => el.dataset.intercept));
  for (const item of items) if (!present.has(String(item.id))) container.append(interceptCard(item));
  container.hidden = !items.length;
}

const LOG_ICONS = { info: "info", bot: "bot", warn: "warn", error: "warn" };

export const logLine = (entry) => h("div", { class: `log-line ${entry.level}` },
  h("time", {}, fmt.time(entry.ts)), icon(LOG_ICONS[entry.level]), h("span", {}, entry.text));
