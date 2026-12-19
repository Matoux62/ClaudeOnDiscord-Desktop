import re

from claude_on_discord import config


def test_page_files_exist():
    html = (config.WEB_DIR / "index.html").read_text(encoding="utf-8")
    files = re.findall(r'(?:src|href)="([^":]+)"', html)
    assert files
    assert [f for f in files if not (config.WEB_DIR / f).is_file()] == []
    assert config.ICON_FILE.is_file()
