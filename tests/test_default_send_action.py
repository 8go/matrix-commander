"""Sending is the default action when no other action is given (#228)."""

import sys

import pytest

import matrix_commander.matrix_commander as mc


class _ArgsChecked(Exception):
    pass


def _send_action_for(monkeypatch, args):
    # stop main_inner() right after initial_check_of_args()
    def _stop():
        raise _ArgsChecked

    monkeypatch.setattr(mc, "check_download_media_dir", _stop)
    # main_inner() creates gs; remove it again after the test
    monkeypatch.setattr(mc, "gs", None, raising=False)
    monkeypatch.setattr(sys, "argv", ["matrix-commander"] + args)
    with pytest.raises(_ArgsChecked):
        mc.main_inner()
    return mc.gs.send_action


@pytest.mark.parametrize(
    "args",
    [[], ["--code"], ["--split", "\\n"], ["-m", "hi"]],
    ids=["bare", "code", "split", "message"],
)
def test_send_is_the_default_action(monkeypatch, args):
    assert _send_action_for(monkeypatch, args) is True


@pytest.mark.parametrize(
    "args",
    [
        ["--listen", "once"],
        ["--tail", "3"],
        ["--joined-rooms"],
        ["--room-create", "x"],
        ["--login", "password"],
        ["--logout", "me"],
        ["--verify"],
        ["--room-invites"],
        ["--version"],
    ],
    ids=lambda a: a[0],
)
def test_other_actions_do_not_send(monkeypatch, args):
    assert _send_action_for(monkeypatch, args) is False
