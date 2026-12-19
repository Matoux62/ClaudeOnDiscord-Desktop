import re

from claude_on_discord import config


def test_page_files_exist():
    html = (config.WEB_DIR / "index.html").read_text(encoding="utf-8")
    files = re.findall(r'(?:src|href)="([^":]+)"', html)
    assert files
    assert [f for f in files if not (config.WEB_DIR / f).is_file()] == []
    assert config.ICON_FILE.is_file()


def test_script_imports_exist():
    scripts = list((config.WEB_DIR / "js").rglob("*.js"))
    assert scripts
    for script in scripts:
        for target in re.findall(r'from "([^"]+)"', script.read_text(encoding="utf-8")):
            assert (script.parent / target).is_file(), f"{script.name}: {target}"


def test_each_css_rule_is_defined_once():
    css = (config.WEB_DIR / "css" / "base.css").read_text(encoding="utf-8").split("@media")[0]
    selectors = re.findall(r"^([^ \n@}][^{\n]*) \{", css, re.M)
    assert len(selectors) > 50
    assert sorted(s for s in set(selectors) if selectors.count(s) > 1) == []
