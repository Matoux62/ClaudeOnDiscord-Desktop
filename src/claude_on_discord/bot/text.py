from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from datetime import datetime

import discord

_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

NameOf = Callable[[discord.abc.User], str]


def now_sentence(now: datetime) -> str:
    return f"It is {_DAYS[now.weekday()]} {now:%Y-%m-%d}, {now:%H:%M}."


def when(t: datetime, now: datetime) -> str:
    days = (now.date() - t.date()).days
    if days == 0:
        return f"{t:%H:%M}"
    if days == 1:
        return f"yesterday {t:%H:%M}"
    if 1 < days < 7:
        return f"{_DAYS[t.weekday()]} {t:%H:%M}"
    return f"{t:%Y-%m-%d %H:%M}"


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


def contains_name(text: str, name: str) -> bool:
    words = _fold(name).split()
    if not words:
        return False
    candidates = [" ".join(words)]
    if len(words) > 1 and len(words[0]) >= 3:
        candidates.append(words[0])
    folded = _fold(text)
    return any(re.search(rf"(?<!\w){re.escape(c)}(?!\w)", folded) for c in candidates)


def readable(m: discord.Message, name_of: NameOf, now: datetime) -> str:
    text = (m.system_content if m.is_system() else m.content) or ""
    for u in m.mentions:
        label = f"@{name_of(u)}"
        text = text.replace(f"<@{u.id}>", label).replace(f"<@!{u.id}>", label)
    for r in m.role_mentions:
        text = text.replace(f"<@&{r.id}>", f"@{r.name}")
    for c in m.channel_mentions:
        text = text.replace(f"<#{c.id}>", f"#{c.name}")
    text = re.sub(r"<@[!&]?\d+>", "@someone", text)
    text = re.sub(r"<#\d+>", "#a-channel", text)
    text = re.sub(r"<a?:(\w+):\d+>", r":\1:", text)
    return re.sub(r"<t:(\d{1,11})(?::\w)?>",
                  lambda t: when(datetime.fromtimestamp(int(t.group(1))).astimezone(), now), text)


def is_image(a: discord.Attachment) -> bool:
    return (a.content_type or "").startswith("image/")


def transcript_line(m: discord.Message, me_id: int, name_of: NameOf, now: datetime) -> str:
    author = name_of(m.author)
    if m.author.id == me_id:
        author += " (you)"
    elif m.author.bot:
        author += " [bot]"
    ref = m.reference.resolved if m.reference else None
    if isinstance(ref, discord.Message):
        author += f" (replying to {name_of(ref.author)})"
    text = readable(m, name_of, now)
    extras = []
    if m.attachments:
        extras.append("[image]" if any(map(is_image, m.attachments)) else "[file]")
    if m.stickers:
        extras.append("[sticker]")
    if m.embeds and not text.strip():
        extras.append("[link]")
    body = " ".join(x for x in [text.strip(), *extras] if x) or "[empty message]"
    return f"[{when(m.created_at.astimezone(), now)}] {author}: {body}"


def message_view(m: discord.Message, me_id: int, name_of: NameOf) -> dict:
    now = datetime.now().astimezone()
    ref = m.reference.resolved if m.reference else None
    reply = None
    if isinstance(ref, discord.Message):
        reply = {"author": name_of(ref.author), "text": readable(ref, name_of, now)[:140]}
    return {
        "id": str(m.id),
        "channel": str(m.channel.id),
        "ts": m.created_at.timestamp(),
        "author": {
            "id": str(m.author.id),
            "name": name_of(m.author),
            "discord_name": m.author.display_name,
            "avatar": m.author.display_avatar.with_size(64).url,
            "me": m.author.id == me_id,
            "bot": m.author.bot,
        },
        "text": readable(m, name_of, now),
        "edited": m.edited_at is not None,
        "reply": reply,
        "attachments": [{"name": a.filename, "url": a.url, "image": is_image(a)} for a in m.attachments],
        "stickers": [s.name for s in m.stickers],
        "embeds": [e.title or e.url or "Embedded content" for e in m.embeds],
    }
