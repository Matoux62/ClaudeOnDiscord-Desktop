from claude_on_discord.core.events import EventHub


def test_poll_returns_only_new_events():
    hub = EventHub()
    hub.emit("a", x=1)
    hub.emit("b")
    assert hub.poll(0)["events"][0] == {"seq": 1, "kind": "a", "data": {"x": 1}}
    assert [e["kind"] for e in hub.poll(1)["events"]] == ["b"]
    assert hub.poll(2) == {"seq": 2, "reset": False, "events": []}


def test_poll_asks_for_a_reset_when_events_were_missed():
    hub = EventHub(size=2)
    for _ in range(5):
        hub.emit("a")
    assert hub.poll(3)["reset"] is False
    assert hub.poll(2)["reset"] is True
    assert hub.poll(99)["reset"] is True


def test_snapshot_keeps_the_logs():
    hub = EventHub()
    hub.log("info", "one")
    hub.emit("status")
    snapshot = hub.snapshot()
    assert snapshot["seq"] == 2 and [line["text"] for line in snapshot["logs"]] == ["one"]


def test_snapshot_merges_the_steps_of_a_call():
    hub = EventHub()
    hub.emit("call", id=1, state="pending", user="x")
    hub.emit("call", id=1, state="done", text="y")
    assert hub.snapshot()["calls"] == [{"id": 1, "state": "done", "user": "x", "text": "y"}]


def test_listeners():
    hub, seen = EventHub(), []
    hub.listen(lambda kind, data: seen.append((kind, data)))
    hub.emit("status", text="Online")
    assert seen == [("status", {"text": "Online"})]
