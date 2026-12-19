from __future__ import annotations

import itertools
import re
import time
from dataclasses import dataclass
from typing import Any

import anthropic

from ..core.credentials import CredentialStore
from ..core.events import EventHub
from ..core.pricing import Tokens, measure
from ..core.prompts import MODERATION, TEXT, PromptStore, render
from ..core.settings import Settings
from ..core.usage import UsageStore

# Thinking counts toward this limit, so a low value could leave no room for the reply.
_MAX_TOKENS = 8000
_TIMEOUT_SECONDS = 90.0
# When one of these models declines, the API answers with another one.
_FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5"}
_FALLBACK_ARGS = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
_DISCORD_LIMIT = 1900

TIMEOUT_TOOL = "timeout_member"
TIMEOUT_MINUTES = (1, 5)


class BrainError(RuntimeError):
    pass


@dataclass
class TimeoutRequest:
    user_id: int
    name: str
    minutes: int
    reason: str


@dataclass
class Context:
    transcript: str
    now: str = ""
    mention_author: str | None = None
    last_is_mine: bool = False
    own_older: list[str] | None = None
    timeout_targets: dict[str, int] | None = None


def timeout_tool(names: list[str]) -> dict:
    return {
        "name": TIMEOUT_TOOL,
        "description": ("Mutes someone on the Discord server (they can no longer write or talk) for 1 or 5 minutes. "
                        "Only use it if this person insults you or really talks to you badly, following the timeout "
                        "rules of the system prompt. It does nothing else."),
        "input_schema": {
            "type": "object",
            "properties": {
                "member": {"type": "string", "enum": names, "description": "Who to time out."},
                "minutes": {"type": "integer", "enum": list(TIMEOUT_MINUTES),
                            "description": "Usually 1, or 5 if they insist or really go too far."},
                "reason": {"type": "string", "description": "Short reason, for the Discord audit log."},
            },
            "required": ["member", "minutes", "reason"],
            "additionalProperties": False,
        },
    }


def parse_timeout(content: list, targets: dict[str, int] | None) -> TimeoutRequest | None:
    for block in content:
        if not targets or block.type != "tool_use" or block.name != TIMEOUT_TOOL:
            continue
        data = block.input if isinstance(block.input, dict) else {}
        name, minutes = data.get("member"), data.get("minutes")
        if name not in targets or minutes not in TIMEOUT_MINUTES:
            return None
        reason = str(data.get("reason") or "").strip()[:200] or "Was rude to the bot"
        return TimeoutRequest(targets[name], name, int(minutes), reason)
    return None


def build_user_message(ctx: Context, bot_name: str) -> str:
    parts = [ctx.now] if ctx.now else []
    if ctx.own_older:
        older = "\n".join(f"- {t}" for t in ctx.own_older)
        parts.append("Your own earlier messages in this channel, a bit older (to stay consistent and not repeat "
                     f"yourself):\n<your_older_messages>\n{older}\n</your_older_messages>")
    parts.append(f"The latest messages in the channel, oldest first:\n<messages>\n{ctx.transcript}\n</messages>")
    if ctx.mention_author:
        task = f"{ctx.mention_author} mentioned you: reply directly to what they said to you."
    elif ctx.last_is_mine:
        task = ("The last message in the channel is yours and nobody has replied since. Do not rephrase what you "
                "just said: bring up something really new.")
    else:
        task = "Nobody mentioned you: join in with a message that reacts to what was just said."
    parts.append(f'{task} Write only the text of your message, without a prefix like "{bot_name}:".')
    return "\n\n".join(parts)


class ClaudeBrain:
    def __init__(self, settings: Settings, credentials: CredentialStore, prompts: PromptStore,
                 usage: UsageStore, hub: EventHub) -> None:
        self._settings = settings
        self._credentials = credentials
        self._prompts = prompts
        self._usage = usage
        self._hub = hub
        self._call_ids = itertools.count(1)
        self._client: anthropic.AsyncAnthropic | None = None
        self._client_secret = ""

    def _get_client(self) -> tuple[anthropic.AsyncAnthropic, str]:
        key_id, secret = self._credentials.active_key()
        if not secret:
            raise BrainError("No Claude API key. Add one in the Keys page.")
        if self._client is None or secret != self._client_secret:
            # The previous client is left open: a reply may still be using it.
            self._client = anthropic.AsyncAnthropic(api_key=secret, max_retries=2, timeout=_TIMEOUT_SECONDS)
            self._client_secret = secret
        return self._client, key_id

    def _check_budget(self) -> None:
        budget = self._settings.get("monthly_budget")
        if budget and self._usage.month_cost() >= budget:
            raise BrainError(f"The monthly limit (${budget:.2f}) is reached. You can raise it in the Usage page.")

    def request_params(self, ctx: Context, system: str | None = None) -> dict:
        name = self._settings.get("bot_name")
        params: dict = {
            "model": self._settings.get("claude_model"),
            "max_tokens": _MAX_TOKENS,
            "system": render(system or self._prompts.get(TEXT), name),
            "messages": [{"role": "user", "content": build_user_message(ctx, name)}],
            "output_config": {"effort": self._settings.get("effort")},
        }
        if ctx.timeout_targets:
            params["system"] += "\n\n" + render(self._prompts.get(MODERATION), name)
            params["tools"] = [timeout_tool(list(ctx.timeout_targets))]
            params["tool_choice"] = {"type": "auto", "disable_parallel_tool_use": True}
        return params

    async def reply(self, ctx: Context, channel: str, system: str | None = None) -> tuple[str, TimeoutRequest | None]:
        self._check_budget()
        client, key_id = self._get_client()
        params = self.request_params(ctx, system)
        model = params["model"]
        start = time.perf_counter()
        call_id = next(self._call_ids)
        self._hub.emit("call", id=call_id, ts=time.time(), channel=channel, model=model, state="pending",
                       effort=params["output_config"]["effort"], targets=list(ctx.timeout_targets or {}),
                       system=params["system"], user=params["messages"][0]["content"])

        def record(served: str, tokens: Tokens, cost: float | None, ok: bool) -> None:
            self._usage.record(key_id=key_id, channel=channel, model=served, tokens=tokens, cost=cost,
                               seconds=time.perf_counter() - start, ok=ok)
            self._hub.emit("usage")

        def finish(state: str, **data: Any) -> None:
            self._hub.emit("call", id=call_id, state=state, seconds=time.perf_counter() - start, **data)

        try:
            if model in _FALLBACK_MODELS:
                response = await client.beta.messages.create(**params, **_FALLBACK_ARGS)
            else:
                response = await client.messages.create(**params)
        except anthropic.APIError as exc:
            record(model, Tokens(), 0.0, ok=False)
            message = explain(exc)
            finish("error", error=message)
            raise BrainError(message) from exc
        tokens, cost = measure(model, response.model, response.usage)
        record(response.model, tokens, cost, ok=True)
        facts = {"served_by": response.model, "input": tokens.input + tokens.cache_read + tokens.cache_write,
                 "output": tokens.output, "cost": cost}
        if response.stop_reason == "refusal":
            message = "Claude declined to answer this conversation."
            finish("error", error=message, **facts)
            raise BrainError(message)
        text = "".join(b.text for b in response.content if b.type == "text").strip()
        text = _strip_prefix(text, self._settings.get("bot_name"))[:_DISCORD_LIMIT]
        timeout = parse_timeout(response.content, ctx.timeout_targets)
        if timeout and not text:
            text = f"{timeout.name}, {timeout.minutes} min \N{WAVING HAND SIGN}"
        request = f"{timeout.name}, {timeout.minutes} min ({timeout.reason})" if timeout else ""
        finish("done", text=text, timeout=request, **facts)
        return text, timeout


def _strip_prefix(text: str, bot_name: str) -> str:
    return re.sub(rf"^\s*{re.escape(bot_name)}\s*(\(you\))?\s*:\s*", "", text, flags=re.I)


async def check_key(secret: str) -> None:
    async with anthropic.AsyncAnthropic(api_key=secret, max_retries=1, timeout=20.0) as client:
        try:
            await client.models.list(limit=1)
        except anthropic.APIError as exc:
            raise BrainError(explain(exc)) from exc


def explain(exc: anthropic.APIError) -> str:
    if isinstance(exc, anthropic.AuthenticationError):
        return "Claude rejected the API key. Check it in the Keys page."
    if isinstance(exc, anthropic.PermissionDeniedError):
        return "This API key does not have access to this model."
    if isinstance(exc, anthropic.NotFoundError):
        return "This Claude model was not found. Choose another one in Settings."
    if isinstance(exc, anthropic.RateLimitError):
        return "Too many requests to Claude. Try again in a moment."
    if isinstance(exc, anthropic.APITimeoutError):
        return "Claude took too long to respond."
    if isinstance(exc, anthropic.APIConnectionError):
        return "Claude is unreachable. Check your internet connection."
    if isinstance(exc, anthropic.APIStatusError):
        if "credit balance" in exc.message.lower():
            return "Your Claude API credit has run out. Add some in the Claude Console."
        if exc.status_code >= 500:
            return f"Claude has a temporary problem (error {exc.status_code})."
        return f"Claude API error ({exc.status_code}): {exc.message}"
    return f"Claude API error: {exc}"
