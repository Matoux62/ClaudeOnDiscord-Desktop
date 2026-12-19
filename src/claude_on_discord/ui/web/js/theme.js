import { state } from "./api.js";

export const THEMES = [
  ["midnight", "Midnight"], ["slate", "Slate"], ["oled", "OLED black"], ["forest", "Forest"],
  ["ember", "Ember"], ["paper", "Paper"], ["frost", "Frost"], ["mint", "Mint"],
];

export function applyTheme() {
  document.documentElement.dataset.theme = state.settings.theme;
}
