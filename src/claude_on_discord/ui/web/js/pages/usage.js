import { call, save, state } from "../api.js";
import { barChart } from "../chart.js";
import { ask, button, fmt, h, icon, segmented, toast } from "../dom.js";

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
      budgetCard(),
      dailyCard(),
      h("div", { class: "two-cols" },
        breakdown("Per model", "Model", report.models.map((r) => ({ ...r, name: fmt.model(r.name) }))),
        breakdown("Per channel", "Channel", report.channels)));
    if (total.unpriced) {
      content.append(h("p", { class: "muted small" },
        `${fmt.int(total.unpriced)} calls used a model with an unknown price and are not in the cost.`));
    }
  }

  function budgetCard() {
    const budget = state.settings.monthly_budget;
    const spent = report.month_cost;
    const ratio = budget ? spent / budget : 0;
    return h("section", { class: "card" },
      h("div", { class: "row" },
        h("div", { class: "grow" }, h("h2", {}, "Monthly limit"),
          h("p", { class: "muted small" }, budget
            ? `${fmt.usd(spent)} of ${fmt.usd(budget)} this month, all keys included. Claude stops replying once it is reached.`
            : "None. With a limit, Claude stops replying once the amount is reached.")),
        ratio >= 1 && h("span", { class: "row small" }, icon("warn"), "Limit reached"),
        button(budget ? "Change" : "Set a limit", editBudget)),
      budget > 0 && h("div", {
        class: `meter ${ratio >= 1 ? "bad" : ratio >= 0.8 ? "warn" : ""}`, role: "meter", "aria-label": "Limit used",
        "aria-valuemin": 0, "aria-valuemax": 100, "aria-valuenow": Math.min(100, Math.round(ratio * 100)),
      }, h("div", { style: `width:${Math.min(100, ratio * 100)}%` })));
  }

  async function editBudget() {
    const answer = await ask({
      title: "Monthly limit", text: "In dollars, for all keys together. Use 0 for no limit.",
      fields: [{ name: "budget", label: "Amount ($)", value: String(state.settings.monthly_budget || "") }],
      confirm: "Save",
    });
    if (!answer) return;
    const value = Number(answer.budget.replace(",", ".").replace("$", "").trim());
    if (Number.isNaN(value)) throw new Error("This is not a valid amount.");
    await save({ monthly_budget: value });
    draw();
    toast(value ? `Limit set to ${fmt.usd(value)} per month.` : "Monthly limit removed.");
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
