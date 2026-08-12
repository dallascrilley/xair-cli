"""Regression tests: --json and --plain must be honoured everywhere.

The README advertises three output modes. Several commands only ever branched
on --json, or on neither, and wrote their human rendering to stdout regardless:
`status --plain`, `scene list/load/save --plain`, `config init` in both machine
modes, and `meters --watch`, whose "Press Ctrl-C to stop" banner broke the
first line of otherwise-valid JSON.
"""

import json
import re

import pytest
from click.testing import CliRunner

from xair.main import cli

# Every command that produces output, in a form that needs no live mixer.
COMMANDS = [
    ["status"],
    ["meters"],
    ["info"],
    ["ch", "1"],
    ["ch", "1", "fader", "-6"],
    ["bus", "1", "fader", "0"],
    ["lr", "mute", "on"],
    ["dca", "1"],
    ["fx", "1"],
    ["rtn", "1"],
    ["scene", "load", "1", "--force"],
    ["scene", "save", "2"],
    ["scene", "show", "1"],
    ["scene", "list"],
    ["raw", "/ch/01/mix/on", "1"],
    ["raw", "/ch/01/mix/on"],
    ["config", "show"],
]


@pytest.mark.parametrize("args", COMMANDS, ids=lambda a: " ".join(a))
def test_json_mode_emits_only_json(args):
    result = CliRunner().invoke(cli, ["--json", "--dry-run", *args])
    assert result.exit_code == 0, result.output
    for line in result.stdout.splitlines():
        if line.strip():
            json.loads(line)


# A key=value line: a bare key, then '=', then anything. `"=" in line` is NOT
# enough — it passes on human text like `/ch/01/mix/fader = (0,)`.
KEY_VALUE = re.compile(r"^[\w.\[\]/-]+=")


@pytest.mark.parametrize("args", COMMANDS, ids=lambda a: " ".join(a))
def test_plain_mode_emits_only_key_value(args):
    result = CliRunner().invoke(cli, ["--plain", "--dry-run", *args])
    assert result.exit_code == 0, result.output
    for line in result.stdout.splitlines():
        if line.strip():
            assert KEY_VALUE.match(line), f"not key=value: {line!r}"


def test_the_key_value_pattern_rejects_human_text():
    """Guard the guard: the old assertion passed on this exact string."""
    assert not KEY_VALUE.match("/ch/01/mix/fader = (0,)")
    assert KEY_VALUE.match("value=[0]")


def test_meters_watch_banner_is_not_on_stdout(monkeypatch):
    """The banner used to be the first line of --json output.

    `--watch` loops until interrupted, so stand in for the Ctrl-C the command
    already handles rather than letting the test hang.
    """
    import time

    real_sleep = time.sleep

    def interrupt(seconds):
        # Only the watch interval; the OSC layer also sleeps, before the
        # command's own KeyboardInterrupt handler is in scope.
        if seconds >= 0.1:
            raise KeyboardInterrupt
        return real_sleep(seconds)

    monkeypatch.setattr(time, "sleep", interrupt)

    result = CliRunner().invoke(cli, ["--json", "--dry-run", "meters", "--watch"])
    assert result.exit_code == 0, result.output
    assert "Press Ctrl-C to stop" not in result.stdout
    assert "Press Ctrl-C to stop" in result.output  # still shown, on stderr
    for line in result.stdout.splitlines():
        if line.strip():
            json.loads(line)


def test_config_init_reports_in_json(tmp_path):
    target = tmp_path / "xair.toml"
    result = CliRunner().invoke(
        cli,
        [
            "--json",
            "--config",
            str(target),
            "config",
            "init",
            "--ip",
            "10.0.0.1",
            "--model",
            "XR18",
        ],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload == {
        "action": "init",
        "path": str(target),
        "ip": "10.0.0.1",
        "model": "XR18",
    }


def test_listing_a_channel_type_is_never_empty():
    """`fx 1` returned an empty document because FX exposes only `type`."""
    for args in (["ch", "1"], ["bus", "1"], ["lr"], ["dca", "1"], ["fx", "1"]):
        result = CliRunner().invoke(cli, ["--json", "--dry-run", *args])
        payload = json.loads(result.stdout)
        assert payload, f"{args} produced an empty document"


def test_dca_listing_includes_color():
    """`dca 1 color` works, so the listing must show it."""
    result = CliRunner().invoke(cli, ["--json", "--dry-run", "dca", "1"])
    assert "color" in json.loads(result.stdout)


def test_config_init_prompts_do_not_pollute_stdout(tmp_path):
    """Prompts landed on the same stdout line as the JSON document."""
    target = tmp_path / "prompted.toml"
    result = CliRunner().invoke(
        cli,
        ["--json", "--config", str(target), "config", "init"],
        input="10.0.0.4\nXR18\n",
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["ip"] == "10.0.0.4"
    assert "Mixer IP address" in result.output  # still prompted, on stderr


def test_config_init_abort_message_is_not_on_stdout(tmp_path):
    """Declining the overwrite wrote "Aborted." to stdout in every mode."""
    target = tmp_path / "exists.toml"
    target.write_text('[connection]\nip = "1.1.1.1"\n')
    result = CliRunner().invoke(
        cli,
        [
            "--json",
            "--config",
            str(target),
            "config",
            "init",
            "--ip",
            "9.9.9.9",
            "--model",
            "XR18",
        ],
        input="n\n",
    )
    assert result.exit_code != 0
    assert result.stdout.strip() == ""
    assert "Aborted." in result.output


def test_config_init_path_survives_quiet(tmp_path):
    """The written path is the result, not a confirmation."""
    target = tmp_path / "quiet.toml"
    result = CliRunner().invoke(
        cli,
        [
            "--json",
            "--quiet",
            "--config",
            str(target),
            "config",
            "init",
            "--ip",
            "10.0.0.5",
            "--model",
            "XR18",
        ],
    )
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["path"] == str(target)
