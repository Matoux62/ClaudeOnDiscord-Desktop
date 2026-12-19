import re

import pytest

from claude_on_discord import config

CSS = (config.WEB_DIR / "css" / "themes.css").read_text(encoding="utf-8")
THEMES = {name: dict(re.findall(r"--([\w-]+):\s*(#[0-9a-f]{6})", body))
          for name, body in re.findall(r'\[data-theme="(\w+)"\]\s*{([^}]*)}', CSS)}


def luminance(color):
    rgb = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_themes_match_everywhere():
    js = (config.WEB_DIR / "js" / "theme.js").read_text(encoding="utf-8")
    assert {name: colors["bg"] for name, colors in THEMES.items()} == config.THEMES
    assert re.findall(r'\["(\w+)", "', js) == list(config.THEMES)


@pytest.mark.parametrize("name", config.THEMES)
def test_theme_is_readable(name):
    t = THEMES[name]
    for background in ("bg", "panel", "raised"):
        assert contrast(t["text"], t[background]) >= 7
        assert contrast(t["muted"], t[background]) >= 4.5, f"muted/{background}"
        for color in ("ok", "warn", "bad", "accent"):
            assert contrast(t[color], t[background]) >= 3, f"{color}/{background}"
    assert contrast(t["bad"], t["panel"]) >= 4.5
    assert contrast(t["on-accent"], t["accent"]) >= 4.5
