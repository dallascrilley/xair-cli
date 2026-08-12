"""Regression tests: negative values must not be parsed as options (D4).

Before the fix, `xair ch 1 fader -6`, `xair ch 1 pan -50` and
`xair ch 1 send.1 -10` all died with "Error: No such option: -6" because Click
treats a leading dash as an option. These tests drive the commands with a mock
mixer and assert the value reaches the mixer layer.
"""

from unittest.mock import MagicMock

import pytest
from click.testing import CliRunner

from xair.main import cli


def _mock_mixer():
    """Mixer whose reads answer with plain numbers, like real hardware."""
    mixer = MagicMock()
    mixer.strip = [MagicMock() for _ in range(18)]
    mixer.bus = [MagicMock() for _ in range(6)]
    for strip in mixer.strip:
        strip.mix.fader = 0.0
        strip.mix.pan = 0
        strip.send = [MagicMock() for _ in range(6)]
        for send in strip.send:
            send.level = 0.0
    for bus in mixer.bus:
        bus.mix.fader = 0.0
    return mixer


@pytest.fixture
def mixer(monkeypatch):
    """Patch Context.connect so commands run against a mock mixer."""
    fake = _mock_mixer()

    def fake_connect(self):
        self.mixer = fake

    monkeypatch.setattr("xair.context.Context.connect", fake_connect)
    monkeypatch.setattr("xair.context.Context.disconnect", lambda self: None)
    return fake


def test_fader_negative_absolute(mixer):
    """`ch 1 fader -6` parses and sets the fader to -6 dB."""
    result = CliRunner().invoke(cli, ["--ip", "10.0.0.1", "ch", "1", "fader", "-6"])
    assert result.exit_code == 0, result.output
    assert mixer.strip[0].mix.fader == -6.0


def test_pan_negative(mixer):
    """`ch 1 pan -50` parses and sets pan to -50."""
    result = CliRunner().invoke(cli, ["--ip", "10.0.0.1", "ch", "1", "pan", "-50"])
    assert result.exit_code == 0, result.output
    assert mixer.strip[0].mix.pan == -50.0


def test_send_negative(mixer):
    """`ch 1 send.1 -10` parses and sets the send level to -10 dB."""
    result = CliRunner().invoke(cli, ["--ip", "10.0.0.1", "ch", "1", "send.1", "-10"])
    assert result.exit_code == 0, result.output
    assert mixer.strip[0].send[0].level == -10.0


def test_bus_fader_negative(mixer):
    """`bus 1 fader -6` parses on the bus command too."""
    result = CliRunner().invoke(cli, ["--ip", "10.0.0.1", "bus", "1", "fader", "-6"])
    assert result.exit_code == 0, result.output
    assert mixer.bus[0].mix.fader == -6.0


def test_double_dash_is_relative_decrease(mixer):
    """`fader --6` still means "6 dB quieter than current" (README claim)."""
    mixer.strip[0].mix.fader = -10.0
    result = CliRunner().invoke(cli, ["--ip", "10.0.0.1", "ch", "1", "fader", "--6"])
    assert result.exit_code == 0, result.output
    assert mixer.strip[0].mix.fader == -16.0


def test_plus_is_relative_increase(mixer):
    """`fader +3` still means "3 dB louder than current"."""
    mixer.strip[0].mix.fader = -10.0
    result = CliRunner().invoke(cli, ["--ip", "10.0.0.1", "ch", "1", "fader", "+3"])
    assert result.exit_code == 0, result.output
    assert mixer.strip[0].mix.fader == -7.0


def test_range_spec_with_relative_decrease(mixer):
    """`bus 1-2 fader --3` (README example) reaches every bus in the range."""
    for bus in mixer.bus:
        bus.mix.fader = 0.0
    result = CliRunner().invoke(cli, ["--ip", "10.0.0.1", "bus", "1-2", "fader", "--3"])
    assert result.exit_code == 0, result.output
    assert mixer.bus[0].mix.fader == -3.0
    assert mixer.bus[1].mix.fader == -3.0


def test_raw_accepts_negative_value(mixer):
    """`raw <path> -1` passes a negative literal through to the mixer."""
    result = CliRunner().invoke(cli, ["--ip", "10.0.0.1", "raw", "/ch/01/mix/on", "-1"])
    assert result.exit_code == 0, result.output
    mixer.send.assert_called_once_with("/ch/01/mix/on", -1)


def test_misplaced_global_flag_is_rejected_not_swallowed(mixer):
    """Passing options through must not silently eat a misplaced --json."""
    result = CliRunner().invoke(
        cli, ["--ip", "10.0.0.1", "ch", "1", "mute", "on", "--json"]
    )
    assert result.exit_code != 0
    assert "Unexpected extra arguments: --json" in result.output
    assert "Global flags go before the command" in result.output


def test_extra_positional_arguments_are_rejected(mixer):
    """Surplus values are an error, not silently dropped."""
    result = CliRunner().invoke(
        cli, ["--ip", "10.0.0.1", "ch", "1", "mute", "on", "extra"]
    )
    assert result.exit_code != 0
    assert "Unexpected extra arguments: extra" in result.output


def test_help_still_works_with_pass_through_options(mixer):
    """Passing unknown options through must not break --help."""
    result = CliRunner().invoke(cli, ["ch", "--help"])
    assert result.exit_code == 0
    assert "CHANNEL can be" in result.output
