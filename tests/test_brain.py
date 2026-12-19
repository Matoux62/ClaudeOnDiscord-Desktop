import asyncio
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from conftest import KEY_A, KEY_B

from claude_on_discord.bot.brain import BrainError, check_key


@pytest.fixture
def api(monkeypatch):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            valid = KEY_A in (self.headers["Authorization"] or "")
            body = b'{"data": [], "has_more": false}' if valid else b'{"error": {"message": "invalid"}}'
            self.send_response(200 if valid else 401)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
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
