import { state } from "../api.js";
import { fmt, h, segmented } from "../dom.js";
import { logLine } from "../widgets.js";

const VIEWS = [["log", "Log"], ["calls", "Claude calls"]];
let view = "log";

export function mount(root) {
  let onlyProblems = false;
  let selected = null;
  const body = h("div");
  root.append(h("div", { class: "page" },
    h("header", { class: "page-head" }, h("h1", { class: "grow" }, "Activity"),
      segmented(VIEWS, view, (v) => { view = v; draw(); }, "View")),
    body));

  const draw = () => (view === "log" ? drawLog() : drawCalls());

  function drawLog() {
    const lines = state.logs.filter((l) => !onlyProblems || ["warn", "error"].includes(l.level)).reverse();
    body.replaceChildren(h("div", { class: "stack" },
      h("label", { class: "check" }, h("input", {
        type: "checkbox", checked: onlyProblems, onchange: (e) => { onlyProblems = e.target.checked; draw(); },
      }), "Only problems"),
      h("section", { class: "card" }, lines.length
        ? h("div", { class: "log" }, lines.map(logLine))
        : h("p", { class: "empty" }, onlyProblems ? "No problems." : "Nothing yet. What the bot does will show up here."))));
  }

  function drawCalls() {
    const calls = [...state.calls.values()].reverse();
    if (!calls.length) {
      body.replaceChildren(h("section", { class: "card" }, h("p", { class: "empty" },
        "No calls since the app started. Every request sent to Claude will show up here with its prompt and reply.")));
      return;
    }
    const call = state.calls.get(selected) ?? calls[0];
    const open = new Set([...body.querySelectorAll("details[open]")].map((d) => d.dataset.name));
    const scroll = body.querySelector(".call-list")?.scrollTop ?? 0;
    const list = h("div", { class: "card call-list" }, calls.map((c) => h("button", {
      class: "call-item", type: "button", "aria-current": c === call ? "true" : undefined,
      onclick: () => { selected = c.id; draw(); },
    },
    h("span", { class: "row" }, h("span", { class: "grow ellipsis" }, c.channel),
      h("span", { class: "muted small" }, fmt.time(c.ts))),
    h("span", { class: "muted small ellipsis" }, result(c)))));
    const part = (name, text) => h("details", { "data-name": name, open: open.has(name) },
      h("summary", {}, name), h("pre", { class: "pre" }, text));
    body.replaceChildren(h("div", { class: "calls" }, list,
      h("section", { class: "card stack" },
        h("h2", {}, `${call.channel}, ${fmt.time(call.ts)}`),
        h("p", { class: "muted small" }, facts(call).join(" · ")),
        h("pre", { class: "pre" }, result(call)),
        call.timeout && h("p", {}, `Timeout requested: ${call.timeout}`),
        part("Message sent", call.user),
        part("System prompt", call.system))));
    body.querySelector(".call-list").scrollTop = scroll;
  }

  draw();
  return { on: (kind) => { if (kind === (view === "log" ? "log" : "call")) draw(); } };
}

function result(c) {
  if (c.state === "pending") return "Claude is writing…";
  return c.error || c.text || "(empty reply)";
}

function facts(c) {
  const list = [fmt.model(c.model), `${c.effort} thinking`];
  if (c.served_by && c.served_by !== c.model) list.push(`answered by ${fmt.model(c.served_by)} after a refusal`);
  if (c.seconds) list.push(fmt.seconds(c.seconds));
  if (c.input) list.push(`${fmt.int(c.input)} tokens read, ${fmt.int(c.output)} written`);
  if (c.cost) list.push(fmt.usd(c.cost));
  if (c.targets.length) list.push(`could time out: ${c.targets.join(", ")}`);
  return list;
}
