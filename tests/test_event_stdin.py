"""Event data from stdin or a file: accept UTF-8/16/32, reject other bytes."""

import asyncio
import json
import logging
import sys
import types

import pytest

import matrix_commander.matrix_commander as mc

EVENT = (
    '{"type": "m.room.message", '
    '"content": {"msgtype": "m.text", "body": "café"}}'
)


class _Stdin:
    def __init__(self, data):
        self.buffer = types.SimpleNamespace(read=lambda: data)


class _Client:
    def __init__(self):
        self.sent = []

    async def room_send(self, room_id, message_type, content, **kwargs):
        self.sent.append((room_id, message_type, content))
        return types.SimpleNamespace(room_id=room_id, event_id="$event")


@pytest.fixture
def state(monkeypatch):
    # gs is normally created in main(); remove it again after the test
    monkeypatch.setattr(mc, "gs", mc.GlobalState(), raising=False)
    mc.gs.log = logging.getLogger("matrix-commander-test")
    mc.gs.pa = types.SimpleNamespace(print_event_id=False)
    mc.gs.credentials = {"access_token": "secret"}

    async def _same_room(client, room):
        return room

    monkeypatch.setattr(mc, "map_roominfo_to_roomid", _same_room)
    return mc.gs


def test_non_unicode_stdin_event_is_dropped_without_traceback(
    state, monkeypatch, caplog
):
    # Latin-1 bytes: not valid UTF-8, no BOM
    monkeypatch.setattr(sys, "stdin", _Stdin(EVENT.encode("latin-1")))
    client = _Client()

    with caplog.at_level(logging.ERROR):
        result = asyncio.run(mc.send_event(client, ["!room:ex.org"], "-"))

    assert result is None
    assert client.sent == []
    assert state.err_count == 1
    assert any(r.getMessage().startswith("E259:") for r in caplog.records)


@pytest.mark.parametrize(
    "data",
    [
        EVENT.encode("utf-8"),
        b"\xef\xbb\xbf" + EVENT.encode("utf-8"),
        # UTF-16LE with BOM, as written by e.g. Windows PowerShell 5.1 ">"
        b"\xff\xfe" + EVENT.encode("utf-16-le"),
        EVENT.encode("utf-16-be"),
        EVENT.encode("utf-32"),
    ],
    ids=["utf-8", "utf-8-bom", "utf-16-le-bom", "utf-16-be", "utf-32"],
)
def test_unicode_stdin_event_is_sent(state, monkeypatch, data):
    monkeypatch.setattr(sys, "stdin", _Stdin(data))
    client = _Client()

    asyncio.run(mc.send_event(client, ["!room:ex.org"], "-"))

    expected = json.loads(EVENT)
    assert client.sent == [
        ("!room:ex.org", expected["type"], expected["content"])
    ]
    assert state.err_count == 0


@pytest.mark.parametrize(
    "data",
    [
        EVENT.encode("utf-8"),
        b"\xef\xbb\xbf" + EVENT.encode("utf-8"),
        b"\xff\xfe" + EVENT.encode("utf-16-le"),
        EVENT.encode("utf-16-be"),
        EVENT.encode("utf-32"),
    ],
    ids=["utf-8", "utf-8-bom", "utf-16-le-bom", "utf-16-be", "utf-32"],
)
def test_unicode_event_file_is_sent(state, tmp_path, data):
    path = tmp_path / "event.json"
    path.write_bytes(data)
    client = _Client()

    asyncio.run(mc.send_event(client, ["!room:ex.org"], str(path)))

    expected = json.loads(EVENT)
    assert client.sent == [
        ("!room:ex.org", expected["type"], expected["content"])
    ]
    assert state.err_count == 0


def test_non_unicode_event_file_is_dropped_without_traceback(
    state, tmp_path, caplog
):
    path = tmp_path / "event.json"
    path.write_bytes(EVENT.encode("latin-1"))
    client = _Client()

    with caplog.at_level(logging.ERROR):
        result = asyncio.run(
            mc.send_event(client, ["!room:ex.org"], str(path))
        )

    assert result is None
    assert client.sent == []
    assert state.err_count == 1
    assert any(r.getMessage().startswith("E259:") for r in caplog.records)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b" \r\n",
        b"\xef\xbb\xbf",
        b"\xef\xbb\xbf\r\n",
        "\r\n".encode("utf-16"),
        " ".encode("utf-32"),
    ],
    ids=["empty", "ws", "utf-8-bom", "utf-8-bom-ws", "utf-16-ws", "utf-32-ws"],
)
def test_empty_stdin_event_is_dropped_without_error(state, monkeypatch, data):
    monkeypatch.setattr(sys, "stdin", _Stdin(data))
    client = _Client()

    asyncio.run(mc.send_event(client, ["!room:ex.org"], "-"))

    assert client.sent == []
    assert state.err_count == 0
