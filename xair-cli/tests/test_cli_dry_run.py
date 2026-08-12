"""Regression tests: --dry-run must work with no mixer at all (D5).

Before the fix, `--dry-run` short-circuited Context.connect and left
`ctx.mixer` as None, so every command family died with
`AttributeError: 'NoneType' object has no attribute ...`.

These tests deliberately use NO mock mixer: they exercise the real
no-mixer path end to end, which is the class of failure the mock-based
suite cannot see.
"""

import json

import pytest
from click.testing import CliRunner

from xair.dryrun import DryRunTransport, build_dry_run_mixer, sent_messages
from xair.main import cli


def _invoke(args):
    """Run the CLI with --dry-run and no IP, isolated from any real config."""
    runner = CliRunner()
    return runner.invoke(cli, ["--dry-run", *args], catch_exceptions=False)


@pytest.mark.parametrize(
    "args, expected_address",
    [
        (["ch", "1", "fader", "-6"], "/ch/01/mix/fader"),
        (["ch", "1", "mute", "on"], "/ch/01/mix/on"),
        (["ch", "1", "pan", "-50"], "/ch/01/mix/pan"),
        (["ch", "1", "send.1", "-10"], "/ch/01/mix/01/level"),
        (["bus", "1", "fader", "0"], "/bus/1/mix/fader"),
        (["lr", "mute", "on"], "/lr/mix/on"),
        (["dca", "1", "mute", "off"], "/dca/1/on"),
        (["rtn", "1", "fader", "-6"], "/rtn/1/mix/fader"),
        (["scene", "load", "3", "--force"], "/-snap/load"),
        (["scene", "save", "2"], "/-snap/save"),
        (["raw", "/ch/01/mix/fader", "0.5"], "/ch/01/mix/fader"),
    ],
)
def test_dry_run_previews_without_a_mixer(args, expected_address):
    """Every command family exits 0 and previews the OSC it would send."""
    result = _invoke(args)
    assert result.exit_code == 0, result.output
    assert "[dry-run] would send" in result.output
    assert expected_address in result.output


def test_dca_mute_sends_exactly_one_message():
    """Probing which properties a channel type has must not issue OSC reads."""
    result = _invoke(["dca", "1", "mute", "off"])
    assert result.exit_code == 0, result.output
    previews = [
        line
        for line in result.output.splitlines()
        if line.startswith("[dry-run]") and "/xinfo" not in line
    ]
    assert previews == ["[dry-run] would send  /dca/1/on 1"]


def test_dry_run_reports_reads_too():
    """A read previews the query it would have issued."""
    result = _invoke(["ch", "1", "fader"])
    assert result.exit_code == 0, result.output
    assert "[dry-run] would query /ch/01/mix/fader" in result.output


def test_dry_run_status_walks_every_channel():
    """`status` reads all strips without a mixer and still exits 0."""
    result = _invoke(["status"])
    assert result.exit_code == 0, result.output
    # An XR18 exposes 16 input strips.
    assert "[dry-run] would query /ch/16/mix/fader" in result.output


def test_dry_run_info_exits_zero():
    """`info` reports the synthetic handshake instead of tracebacking."""
    result = _invoke(["info"])
    assert result.exit_code == 0, result.output
    assert "[dry-run] would query /xinfo" in result.output


def test_dry_run_never_raises_attribute_error():
    """The original failure mode was an AttributeError on a None mixer."""
    result = _invoke(["ch", "1", "mute", "on"])
    assert result.exception is None
    assert "NoneType" not in result.output


def test_dry_run_banner_names_the_target():
    """The user is told nothing was sent, and to what it would have gone."""
    result = _invoke(["ch", "1", "mute", "on"])
    assert "Dry-run mode: nothing is sent to XR18" in result.output


def test_dry_run_quiet_still_previews():
    """--quiet drops the banner but keeps the preview, which is the payload."""
    result = _invoke(["--quiet", "ch", "1", "mute", "on"])
    assert result.exit_code == 0, result.output
    assert "Dry-run mode" not in result.output
    assert "[dry-run] would send  /ch/01/mix/on" in result.output


def test_dry_run_json_stdout_stays_parseable():
    """Previews go to stderr so --json stdout remains a single document."""
    runner = CliRunner()
    result = runner.invoke(cli, ["--json", "--dry-run", "scene", "load", "1", "-f"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["action"] == "load"
    assert payload["dry_run"] is True


def test_dry_run_marks_scene_and_raw_as_not_done():
    """Dry-run must not claim it loaded a scene or sent a message."""
    assert "Would load scene 3" in _invoke(["scene", "load", "3", "-f"]).output
    assert "Would send:" in _invoke(["raw", "/ch/01/mix/on", "1"]).output


class TestDryRunMixer:
    """Unit-level checks on the dry-run mixer itself."""

    def test_records_every_message(self):
        mixer = build_dry_run_mixer("XR18", "10.0.0.1", echo=lambda line: None)
        mixer.strip[0].mix.fader = -6.0
        addresses = [address for address, _ in sent_messages(mixer)]
        assert "/xinfo" in addresses
        assert "/ch/01/mix/fader" in addresses

    def test_pan_reaches_the_osc_layer(self):
        """Guards the pan property that used to silently go nowhere."""
        mixer = build_dry_run_mixer("XR18", "10.0.0.1", echo=lambda line: None)
        mixer.strip[0].mix.pan = -50
        sent = dict(sent_messages(mixer))
        assert "/ch/01/mix/pan" in sent
        assert sent["/ch/01/mix/pan"] == pytest.approx(0.25)

    def test_no_socket_is_bound(self):
        """Dry-run must work with no network stack available."""
        mixer = build_dry_run_mixer("XR18", None, echo=lambda line: None)
        assert isinstance(mixer.server, DryRunTransport)
        assert not hasattr(mixer.server, "socket")

    def test_reads_answer_with_placeholders(self):
        """Reads are answered so commands can format output."""
        mixer = build_dry_run_mixer("XR18", "10.0.0.1", echo=lambda line: None)
        assert mixer.strip[0].config.name == ""
        assert mixer.strip[0].mix.fader == -90

    def test_sent_messages_is_empty_for_a_live_mixer(self):
        assert sent_messages(object()) == ()

    def test_transport_is_restored_after_build(self):
        """The patch that swaps the transport must not leak."""
        from xair_api import xair as xair_transport

        before = xair_transport.OSCClientServer
        build_dry_run_mixer("XR18", "10.0.0.1", echo=lambda line: None)
        assert xair_transport.OSCClientServer is before
