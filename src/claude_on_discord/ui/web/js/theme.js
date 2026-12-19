import { call, state } from "./api.js";

export const THEMES = [
  ["midnight", "Midnight"], ["slate", "Slate"], ["oled", "OLED black"], ["forest", "Forest"],
  ["ember", "Ember"], ["paper", "Paper"], ["frost", "Frost"], ["mint", "Mint"],
];

export function applyTheme() {
  document.documentElement.dataset.theme = state.settings.theme;
  const style = getComputedStyle(document.documentElement);
  const color = (name) => style.getPropertyValue(name).trim();
  call("paint_title_bar", color("--panel"), color("--text"), style.colorScheme === "dark").catch(console.error);
}
