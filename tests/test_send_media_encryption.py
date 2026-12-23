"""Send media with "url" to unencrypted and "file" to encrypted rooms."""

import asyncio
import logging
import pathlib
import types

import pytest
from nio import MatrixRoom, UploadResponse

import matrix_commander.matrix_commander as mc

PNG = str(pathlib.Path(__file__).with_name("test.s.png"))
KEYS = {"v": "v2", "key": {"k": "key"}, "iv": "iv", "hashes": {"sha256": "h"}}
PLAIN = {"url": "mxc://ex.org/False"}
ENCRYPTED = {"file": {"url": "mxc://ex.org/True", **KEYS}}


class _Client:
    def __init__(self):
        rooms = {"!plain1": False, "!plain2": False, "!enc": True}
        self.rooms = {r: MatrixRoom(r, "@me", e) for r, e in rooms.items()}
        self.uploads = []
        self.sent = []

    async def upload(self, f, encrypt, **kwargs):
        self.uploads.append(encrypt)
        resp = UploadResponse(f"mxc://ex.org/{encrypt}")
        return resp, KEYS if encrypt else None

    async def room_send(self, room_id, content, **kwargs):
        media = {k: content[k] for k in ("url", "file") if k in content}
        self.sent.append((room_id, media))
        return types.SimpleNamespace(room_id=room_id, event_id="$event")


@pytest.mark.parametrize("function", ["send_file", "send_image"])
@pytest.mark.parametrize(
    "expected, uploads",
    [
        ([("!plain1", PLAIN)], [False]),
        ([("!enc", ENCRYPTED)], [True]),
        ([("!unknown", ENCRYPTED)], [True]),
        (
            [("!plain1", PLAIN), ("!enc", ENCRYPTED), ("!plain2", PLAIN)],
            [False, True],
        ),
    ],
    ids=["plain", "encrypted", "unknown", "mixed"],
)
def test_media_matches_room(monkeypatch, function, expected, uploads):
    # gs is normally created in main(); remove it again after the test
    monkeypatch.setattr(mc, "gs", mc.GlobalState(), raising=False)
    mc.gs.log = logging.getLogger("matrix-commander-test")
    mc.gs.pa = types.SimpleNamespace(print_event_id=False)
    mc.gs.credentials = {"access_token": "secret"}
    monkeypatch.setattr(mc.magic, "from_file", lambda *a, **k: "image/png")
    client = _Client()

    rooms = [room for room, _ in expected]
    asyncio.run(getattr(mc, function)(client, rooms, PNG))

    assert client.uploads == uploads
    assert client.sent == expected
    assert mc.gs.err_count == 0
