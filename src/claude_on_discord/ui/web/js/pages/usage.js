import { call, state } from "../api.js";
import { barChart } from "../chart.js";
import { button, fmt, h, segmented } from "../dom.js";

const PERIODS = [["1", "Today"], ["7", "7 days"], ["30", "30 days"], ["90", "90 days"]];

const METRICS = {
  cost: { label: "Cost", value: (d) => d.cost, format: fmt.usd },
  calls: { label: "Calls", value: (d) => d.calls, format: fmt.int },
  tokens: { label: "Tokens", value: (d) => d.input + d.output, format: fmt.compact },
};

const table = (column, rows) => h("table", {},
  h("thead", {}, h("tr", {}, h("th", {}, column),
    ["Calls", "Tokens", "Cost"].map((title) => h("th", { class: "num" }, title)))),
  h("tbody", {}, rows.map((r) => h("tr", {}, h("td", {}, r.name), h("td", { class: "num" }, fmt.int(r.calls)),
    h("td", { class: "num" }, fmt.compact(r.input + r.output)), h("td", { class: "num" }, fmt.usd(r.cost))))));

const breakdown = (title, column, rows) => h("section", { class: "card" }, h("h2", {}, title),
  rows.length ? table(column, rows) : h("p", { class: "empty" }, "No calls in this period."));

export function mount(root) {
  let days = "30";
  let keyId = "";
  let metric = "cost";
  let view = "chart";
  let report = null;

  const content = h("div", { class: "sections" });
  root.append(h("div", { class: "page" },
    h("header", { class: "page-head" }, h("h1", { class: "grow" }, "Usage"),
      button("Claude Console", () => call("open_link", "claude_usage"), { icon: "external", kind: "quiet" })),
    h("div", { class: "row" },
      segmented(PERIODS, days, (v) => { days = v; return load(); }, "Period"),
      h("select", { class: "key-filter", "aria-label": "API key", onchange: (e) => { keyId = e.target.value; load(); } },
        h("option", { value: "" }, "All keys"),
        state.credentials.keys.map((k) => h("option", { value: k.id }, k.label)))),
    content,
    h("p", { class: "muted small" },
      "Estimate based on public prices, for the calls made by this app. The billed amount is in the Claude Console.")));

  async function load() {
    const wanted = days + keyId;
    const loaded = await call("usage", days, keyId);
    if (wanted !== days + keyId) return;
    report = loaded;
    draw();
  }

  function draw() {
    const { total, previous } = report;
    const tile = (label, value, note) => h("div", { class: "tile" },
      h("div", { class: "muted small" }, label), h("div", { class: "value" }, value), h("div", { class: "muted small" }, note));
    const before = days === "1" ? "yesterday" : `the previous ${days} days`;
    const change = previous.cost > 0
      ? `${total.cost >= previous.cost ? "+" : "−"}${fmt.int(Math.abs(total.cost / previous.cost - 1) * 100)}% vs ${before}`
      : "No earlier data";
    content.replaceChildren(
      h("div", { class: "tiles" },
        tile("Estimated cost", fmt.usd(total.cost), change),
        tile("Calls", fmt.int(total.calls), total.errors ? `${fmt.int(total.errors)} failed` : "no errors"),
        tile("Tokens read", fmt.compact(total.input), "prompt and messages"),
        tile("Tokens written", fmt.compact(total.output), "thinking included")),
      dailyCard(),
      h("div", { class: "two-cols" },
        breakdown("Per model", "Model", report.models.map((r) => ({ ...r, name: fmt.model(r.name) }))),
        breakdown("Per channel", "Channel", report.channels)));
    if (total.unpriced) {
      content.append(h("p", { class: "muted small" },
        `${fmt.int(total.unpriced)} calls used a model with an unknown price and are not in the cost.`));
    }
  }

  function dailyCard() {
    const body = h("div");
    const redraw = () => {
      const days = [...report.series].reverse().filter((d) => d.calls).map((d) => ({ ...d, name: fmt.day(d.day, true) }));
      if (!days.length) body.replaceChildren(h("p", { class: "empty" }, "No calls in this period."));
      else if (view === "table") body.replaceChildren(h("div", { class: "scroll" }, table("Day", days)));
      else body.replaceChildren(barChart(report.series, METRICS[metric], body.clientWidth));
    };
    let width = 0;
    new ResizeObserver(() => {
      if (!body.clientWidth || body.clientWidth === width) return;
      width = body.clientWidth;
      redraw();
    }).observe(body);
    return h("section", { class: "card" },
      h("div", { class: "row" }, h("h2", { class: "grow" }, "Per day"),
        segmented(Object.entries(METRICS).map(([k, m]) => [k, m.label]), metric, (v) => { metric = v; redraw(); }, "Metric"),
        segmented([["chart", "Chart"], ["table", "Table"]], view, (v) => { view = v; redraw(); }, "View")),
      body);
  }

  load();
  return { on: (kind) => { if (kind === "usage") load(); } };
}
