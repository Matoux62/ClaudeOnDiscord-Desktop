from datetime import datetime, timedelta
from types import SimpleNamespace as NS

import pytest

from claude_on_discord.bot.text import contains_name, readable, transcript_line, when

NOW = datetime(2026, 12, 19, 21, 30).astimezone()


@pytest.mark.parametrize(("ago", "expected"), [
    (timedelta(0), "21:30"), (timedelta(days=1), "yesterday 21:30"), (timedelta(days=3), "Wednesday 21:30"),
    (timedelta(days=30), "2026-11-19 21:30"),
])
def test_when(ago, expected):
    assert when(NOW - ago, NOW) == expected


def user(uid, name, bot=False):
    return NS(id=uid, display_name=name, bot=bot)


def message(text, author=None, **kw):
    base = {"content": text, "system_content": text, "is_system": lambda: False, "mentions": [], "role_mentions": [],
            "channel_mentions": [], "reference": None, "attachments": [], "stickers": [], "embeds": [],
            "created_at": NOW, "author": author or user(2, "Paul")}
    return NS(**{**base, **kw})


def name_of(u):
    return u.display_name


def test_readable_replaces_discord_tags():
    m = message("<@1> <@!3> <@&5> <#7> <@99> <a:pepe:123> <:ok:4>", mentions=[user(1, "Claude"), user(3, "Lea")],
                role_mentions=[NS(id=5, name="mods")], channel_mentions=[NS(id=7, name="games")])
    assert readable(m, name_of, NOW) == "@Claude @Lea @mods #games @someone :pepe: :ok:"


def test_readable_ignores_absurd_timestamps():
    assert readable(message("<t:99999999999999999999>"), name_of, NOW) == "<t:99999999999999999999>"


def test_transcript_line():
    assert transcript_line(message("yo"), 1, name_of, NOW) == "[21:30] Paul: yo"
    assert transcript_line(message("", user(1, "Claude", True)), 1, name_of, NOW) == \
        "[21:30] Claude (you): [empty message]"
    image = NS(content_type="image/png")
    assert transcript_line(message("", user(4, "Bip", True), attachments=[image]), 1, name_of, NOW) == \
        "[21:30] Bip [bot]: [image]"


@pytest.mark.parametrize(("text", "name", "expected"), [
    ("Claude what do you think", "Claude", True),
    ("hey CLAUDE!", "claude", True),
    ("hi rene ?", "Ren\u00e9", True),
    ("hi renee", "Ren\u00e9", False),
    ("it is in the cloud", "Claude", False),
    ("claudette is here", "Claude", False),
    ("yo claude", "Claude the wise", True),
    ("I like C++ a lot", "C++", True),
    ("nothing", "", False),
])
def test_contains_name(text, name, expected):
    assert contains_name(text, name) is expected
