import { fmt, h } from "./dom.js";

const HEIGHT = 230;
const LEFT = 64;
const TOP = 8;
const BOTTOM = 26;
const BASE = HEIGHT - BOTTOM;

function svg(tag, attrs, ...children) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  el.append(...children);
  return el;
}

// Rounds the axis to 1, 2, 4, 5 or 10 times a power of ten, so its middle stays a simple number.
function niceMax(max) {
  if (!(max > 0)) return 1;
  const unit = 10 ** Math.floor(Math.log10(max));
  return [1, 2, 4, 5, 10].find((n) => n * unit >= max * 0.999) * unit;
}

export function barChart(days, { label, value, format }, width) {
  const top = niceMax(Math.max(...days.map(value)));
  const y = (v) => TOP + (BASE - TOP) * (1 - v / top);
  const band = (width - LEFT) / days.length;
  const bar = Math.min(24, Math.max(2, band - 2));
  const tooltip = h("div", { class: "tooltip", hidden: true });
  const plot = svg("svg", { viewBox: `0 0 ${width} ${HEIGHT}`, role: "group", "aria-label": `${label} per day` });

  for (const t of [0, top / 2, top]) {
    plot.append(svg("line", { class: "grid", x1: LEFT, x2: width, y1: y(t), y2: y(t) }),
      svg("text", { x: LEFT - 10, y: y(t) + 4, "text-anchor": "end" }, format(t)));
  }

  const labelEvery = Math.ceil(days.length / 8);
  days.forEach((d, i) => {
    const v = value(d);
    const x = LEFT + band * i + (band - bar) / 2;
    const show = () => {
      tooltip.hidden = false;
      tooltip.replaceChildren(h("b", {}, format(v)), h("span", { class: "muted small" }, fmt.day(d.day, true)));
      tooltip.style.left = `${Math.min(92, Math.max(8, ((x + bar / 2) / width) * 100))}%`;
      tooltip.style.top = `${Math.max(48, y(v) - 8)}px`;
    };
    const hide = () => { tooltip.hidden = true; };
    const hit = svg("rect", {
      class: "hit", x: LEFT + band * i, y: 0, width: band, height: BASE,
      tabindex: v ? 0 : -1, role: "img", "aria-label": `${fmt.day(d.day, true)}: ${format(v)}`,
    });
    for (const event of ["pointerenter", "focus"]) hit.addEventListener(event, show);
    for (const event of ["pointerleave", "blur"]) hit.addEventListener(event, hide);
    plot.append(hit);
    if (v) {
      const r = Math.min(4, bar / 2, BASE - y(v));
      plot.append(svg("path", {
        class: "bar", "pointer-events": "none",
        d: `M${x} ${BASE}V${y(v) + r}q0 ${-r} ${r} ${-r}h${bar - 2 * r}q${r} 0 ${r} ${r}V${BASE}z`,
      }));
    }
    const last = days.length - 1;
    if ((last - i) % labelEvery === 0) {
      plot.append(svg("text", {
        x: x + bar / 2, y: HEIGHT - 6, "text-anchor": i === last && last ? "end" : "middle",
      }, fmt.day(d.day)));
    }
  });
  return h("div", { class: "chart" }, plot, tooltip);
}
