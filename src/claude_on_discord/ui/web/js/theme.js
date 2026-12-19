import { call, state } from "./api.js";

export const THEMES = [
  ["midnight", "Midnight"], ["slate", "Slate"], ["oled", "OLED black"], ["forest", "Forest"],
  ["ember", "Ember"], ["paper", "Paper"], ["frost", "Frost"], ["mint", "Mint"],
];

const root = document.documentElement;

export const cssColor = (name) => getComputedStyle(root).getPropertyValue(name).trim();

const luminance = (hex) => {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};

export const contrast = (a, b) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
};

export function applyTheme() {
  const { theme, accent } = state.settings;
  root.dataset.theme = theme;
  root.style.removeProperty("--accent");
  root.style.removeProperty("--on-accent");
  if (accent) {
    root.style.setProperty("--accent", accent);
    root.style.setProperty("--on-accent", contrast(accent, "#ffffff") >= contrast(accent, "#101010") ? "#ffffff" : "#101010");
  }
  call("paint_title_bar", cssColor("--panel"), cssColor("--text"), getComputedStyle(root).colorScheme === "dark")
    .catch(console.error);
}
