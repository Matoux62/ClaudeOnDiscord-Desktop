import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from conftest import KEY_A, KEY_B

from claude_on_discord.bot.brain import BrainError, ClaudeBrain, Context, check_key


@pytest.fixture
def api(monkeypatch):
    class Handler(BaseHTTPRequestHandler):
        requests = []
        keys = []
        status = 200
        content = [{"type": "text", "text": "Claude: hi"}]
        stop_reason = "end_turn"

        def do_GET(self):
            valid = KEY_A in (self.headers["Authorization"] or "")
            self.answer(200 if valid else 401, {"data": [], "has_more": False})

        def do_POST(self):
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            Handler.requests.append(request)
            Handler.keys.append(self.headers["Authorization"].removeprefix("Bearer "))
            if Handler.status != 200:
                self.answer(Handler.status, {"type": "error", "error": {
                    "type": "x", "message": "Your credit balance is too low"}})
                return
            self.answer(200, {
                "id": "msg_1", "type": "message", "role": "assistant", "model": request["model"],
                "content": Handler.content, "stop_reason": Handler.stop_reason, "stop_sequence": None,
                "usage": {"input_tokens": 1000, "output_tokens": 100}})

        def answer(self, status, data):
            body = json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    monkeypatch.setenv("ANTHROPIC_BASE_URL", f"http://127.0.0.1:{server.server_port}")
    yield Handler
    server.shutdown()
    server.server_close()


def test_check_key(api):
    asyncio.run(check_key(KEY_A))
    with pytest.raises(BrainError, match="rejected"):
        asyncio.run(check_key(KEY_B))


def test_check_key_without_network(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:1")
    with pytest.raises(BrainError, match="unreachable"):
        asyncio.run(check_key(KEY_A))


@pytest.fixture
def brain(settings, credentials, prompts, usage, hub):
    return ClaudeBrain(settings, credentials, prompts, usage, hub)


CTX = Context(transcript="[21:00] Paul: yo", mention_author="Paul")


def test_reply(api, brain, credentials):
    credentials.add_key("a", KEY_A)
    assert asyncio.run(brain.reply(CTX, "#general")) == ("hi", None)
    (sent,) = api.requests
    assert sent["system"].startswith("You are Claude,")
    assert "[21:00] Paul: yo" in sent["messages"][0]["content"]
    assert "Paul mentioned you" in sent["messages"][0]["content"]


def test_changing_key_applies_to_the_next_reply(api, brain, credentials):
    async def run():
        credentials.add_key("a", KEY_A)
        await brain.reply(CTX, "#general")
        credentials.activate_key(credentials.add_key("b", KEY_B))
        await brain.reply(CTX, "#general")
    asyncio.run(run())
    assert api.keys == [KEY_A, KEY_B]


def test_reply_errors_are_explained(api, brain, credentials):
    with pytest.raises(BrainError, match="No Claude API key"):
        asyncio.run(brain.reply(CTX, "#general"))
    credentials.add_key("a", KEY_A)
    api.status = 400
    with pytest.raises(BrainError, match="credit has run out"):
        asyncio.run(brain.reply(CTX, "#general"))
    api.status, api.stop_reason = 200, "refusal"
    with pytest.raises(BrainError, match="declined"):
        asyncio.run(brain.reply(CTX, "#general"))


@pytest.mark.parametrize(("model", "fallback"), [("claude-haiku-5-5", None), ("claude-opus-5-5", "default")])
def test_selected_model_is_used(api, brain, credentials, settings, model, fallback):
    credentials.add_key("a", KEY_A)
    settings.update({"claude_model": model})
    asyncio.run(brain.reply(CTX, "#general"))
    assert api.requests[0]["model"] == model
    assert api.requests[0].get("fallbacks") == fallback


def test_selected_effort_is_used(api, brain, credentials, settings):
    credentials.add_key("a", KEY_A)
    settings.update({"effort": "low"})
    asyncio.run(brain.reply(CTX, "#general"))
    assert api.requests[0]["output_config"] == {"effort": "low"}


def timeout_call(member="Paul", minutes=5):
    return {"type": "tool_use", "id": "t1", "name": "timeout_member",
            "input": {"member": member, "minutes": minutes, "reason": "rude"}}


def test_timeout_is_only_offered_for_allowed_members(api, brain, credentials):
    credentials.add_key("a", KEY_A)
    asyncio.run(brain.reply(CTX, "#general"))
    assert "tools" not in api.requests[0] and "timeout_member" not in api.requests[0]["system"]
    api.content = [{"type": "text", "text": "bye"}, timeout_call()]
    text, timeout = asyncio.run(brain.reply(Context(transcript="x", timeout_targets={"Paul": 2}), "#general"))
    assert (text, timeout.user_id, timeout.minutes) == ("bye", 2, 5)
    assert api.requests[1]["tools"][0]["input_schema"]["properties"]["member"]["enum"] == ["Paul"]
    assert "Timeouts" in api.requests[1]["system"]


@pytest.mark.parametrize("call", [timeout_call("Owner"), timeout_call(minutes=60)])
def test_invalid_timeouts_are_ignored(api, brain, credentials, call):
    credentials.add_key("a", KEY_A)
    api.content = [{"type": "text", "text": "bye"}, call]
    assert asyncio.run(brain.reply(Context(transcript="x", timeout_targets={"Paul": 2}), "#general")) == ("bye", None)


def test_active_prompt_is_used(api, brain, credentials, prompts):
    credentials.add_key("a", KEY_A)
    prompts.select("text", prompts.create("text", "Pirate", "{bot_name} is a pirate {here}"))
    asyncio.run(brain.reply(CTX, "#general"))
    assert api.requests[0]["system"] == "Claude is a pirate {here}"


def test_custom_timeout_rules_are_used(api, brain, credentials, prompts):
    credentials.add_key("a", KEY_A)
    prompts.select("moderation", prompts.create("moderation", "Soft", "{bot_name} is very patient"))
    asyncio.run(brain.reply(Context(transcript="x", timeout_targets={"Paul": 2}), "#general"))
    assert api.requests[0]["system"].endswith("Claude is very patient")


def test_calls_are_counted(api, brain, credentials, usage):
    credentials.add_key("a", KEY_A)
    asyncio.run(brain.reply(CTX, "#general"))
    api.status = 400
    with pytest.raises(BrainError):
        asyncio.run(brain.reply(CTX, "#general"))
    total = usage.report(1, credentials.active_key()[0])["total"]
    assert (total["calls"], total["errors"], total["input"], total["output"]) == (2, 1, 1000, 100)
    assert total["cost"] == pytest.approx((1000 * 0.10 + 100 * 0.50) / 1e6)


def test_monthly_limit_blocks_calls(api, brain, credentials, settings):
    credentials.add_key("a", KEY_A)
    settings.update({"claude_model": "claude-opus-5-5", "monthly_budget": 0.01})
    asyncio.run(brain.reply(CTX, "#general"))
    asyncio.run(brain.reply(CTX, "#general"))
    with pytest.raises(BrainError, match="monthly limit"):
        asyncio.run(brain.reply(CTX, "#general"))
    assert len(api.requests) == 2


def test_calls_can_be_inspected_without_the_key(api, brain, credentials, hub):
    credentials.add_key("a", KEY_A)
    asyncio.run(brain.reply(CTX, "#general"))
    (call,) = hub.snapshot()["calls"]
    assert (call["state"], call["text"], call["input"]) == ("done", "hi", 1000)
    assert "yo" in call["user"] and KEY_A not in json.dumps(call)
    api.stop_reason = "refusal"
    with pytest.raises(BrainError):
        asyncio.run(brain.reply(CTX, "#general"))
    assert hub.snapshot()["calls"][1]["state"] == "error"
