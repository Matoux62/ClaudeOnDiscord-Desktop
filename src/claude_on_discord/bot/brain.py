from __future__ import annotations

import anthropic


class BrainError(RuntimeError):
    pass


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
