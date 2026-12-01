"""Piped stdin event must be rejected cleanly when it is not valid UTF-8."""

import asyncio
import logging
import sys

import matrix_commander.matrix_commander as mc

EVENT = (
    '{"type": "m.room.message", '
    '"content": {"msgtype": "m.text", "body": "café"}}'
)


class _NonUtf8Buffer:
    def read(self):
        # UTF-16LE with BOM, as written by e.g. Windows PowerShell 5.1 ">"
        return b"\xff\xfe" + EVENT.encode("utf-16-le")


class _NonUtf8Stdin:
    buffer = _NonUtf8Buffer()


def test_non_utf8_stdin_event_is_dropped_without_traceback(
    monkeypatch, caplog
):
    # gs is normally created in main(); remove it again after the test
    monkeypatch.setattr(mc, "gs", mc.GlobalState(), raising=False)
    mc.gs.log = logging.getLogger("matrix-commander-test")
    before = mc.gs.err_count
    monkeypatch.setattr(sys, "stdin", _NonUtf8Stdin())

    with caplog.at_level(logging.ERROR):
        result = asyncio.run(mc.send_event(None, ["!room:example.org"], "-"))

    assert result is None
    assert mc.gs.err_count == before + 1
    assert any(r.getMessage().startswith("E259:") for r in caplog.records)
