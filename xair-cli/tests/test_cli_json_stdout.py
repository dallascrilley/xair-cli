"""Regression tests: under --json, stdout must be machine-readable.

Set operations used to print human text to stdout even with --json
(`fader = -6.0 dB`, `Sent: /ch/01/mix/on 1`), so a script could not parse the
result of a write. The contract now is: preview/progress goes to stderr, and
stdout carries one JSON document per affected target.
"""

import json

import pytest
from click.testing import CliRunner

from xair.main import cli


def _stdout_documents(args):
    """Run under --json --dry-run and parse every stdout line."""
    result = CliRunner().invoke(cli, ["--json", "--dry-run", *args])
    assert result.exit_code == 0, result.output
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    return [json.loads(line) for line in lines]


@pytest.mark.parametrize(
    "args",
    [
        ["ch", "1", "fader", "-6"],
        ["ch", "1", "mute", "on"],
        ["ch", "1", "mute", "toggle"],
        ["ch", "1", "name", "Kick"],
        ["ch", "1", "pan", "-50"],
        ["ch", "1", "send.1", "-10"],
        ["ch", "1", "gain", "20"],
        ["ch", "1", "phantom", "on"],
        ["ch", "1", "fader"],
        ["bus", "1", "fader", "0"],
        ["lr", "mute", "on"],
        ["dca", "1", "mute", "off"],
        ["rtn", "1", "fader", "-6"],
        ["raw", "/ch/01/mix/on", "1"],
        ["raw", "/ch/01/mix/on"],
        ["scene", "load", "1", "--force"],
        ["scene", "save", "2"],
        ["info"],
        ["status"],
        ["meters"],
        ["config", "show"],
        ["dca", "1"],
        ["fx", "1", "type", "5"],
    ],
)
def test_stdout_is_json(args):
    """Every stdout line parses as JSON — no stray human text."""
    docs = _stdout_documents(args)
    assert docs, f"{args} produced no stdout document"


@pytest.mark.parametrize(
    "line",
    ["ch 1 fader -6", "ch 1 mute on", "raw /ch/01/mix/on 1", "raw /ch/01/mix/on"],
)
def test_batch_stdout_is_json(line):
    """Batch used to echo raw text for `raw`, and nothing at all for a set."""
    result = CliRunner().invoke(
        cli, ["--json", "--dry-run", "batch"], input=line + "\n"
    )
    assert result.exit_code == 0, result.output
    lines = [ln for ln in result.stdout.splitlines() if ln.strip()]
    assert lines, f"batch produced no stdout for: {line}"
    for ln in lines:
        json.loads(ln)


def test_one_document_per_target():
    """A multi-channel write emits one document per channel."""
    docs = _stdout_documents(["ch", "1-3", "fader", "-6"])
    assert len(docs) == 3
    assert all(doc == {"fader": -6.0, "unit": "dB"} for doc in docs)


def test_raw_set_reports_the_message():
    (doc,) = _stdout_documents(["raw", "/ch/01/mix/on", "1"])
    assert doc == {"path": "/ch/01/mix/on", "value": 1, "dry_run": True}


def test_human_mode_is_unchanged():
    """Without --json the readable confirmation still goes to stdout."""
    result = CliRunner().invoke(cli, ["--dry-run", "ch", "1", "fader", "-6"])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "fader = -6.0 dB"


def test_plain_mode_is_key_value():
    result = CliRunner().invoke(cli, ["--plain", "--dry-run", "ch", "1", "fader", "-6"])
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "fader=-6.0"


def test_quiet_suppresses_confirmations():
    result = CliRunner().invoke(
        cli, ["--json", "--quiet", "--dry-run", "ch", "1", "fader", "-6"]
    )
    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == ""
