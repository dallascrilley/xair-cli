"""Regression tests for channel property routing.

Two defects guarded here:

1. The DCA fallback used to match on the mixer attribute name rather than the
   requested property. `eq`, `gate` and `comp` all map to attr="on", and a DCA
   exposes a top-level `on`, so `xair dca 1 comp off` silently sent
   `/dca/1/on 0` — muting a DCA on live hardware while reporting "comp".
2. `mute toggle` is documented in three help texts but never toggled: the
   conversion mapped anything that was not on/true/1 to "muted", so `toggle`
   always muted.

These run through the dry-run transport so the assertions are about the OSC
messages that would reach the mixer, not about a mock's attribute bag.
"""

import pytest
from click.testing import CliRunner

from xair.main import cli


def _osc(args):
    """Run a command in dry-run and return the OSC messages it would send."""
    result = CliRunner().invoke(cli, ["--dry-run", "--quiet", *args])
    sends = [
        line.split("would send  ", 1)[1]
        for line in result.output.splitlines()
        if "would send  " in line
    ]
    return result, sends


@pytest.mark.parametrize("prop", ["eq", "gate", "comp", "fader", "pan", "lr"])
def test_dca_rejects_properties_it_does_not_have(prop):
    """A DCA must refuse these, not reroute them to its mute attribute."""
    result, sends = _osc(["dca", "1", prop, "on"])
    assert result.exit_code != 0
    assert f"Property '{prop}' not available" in result.output
    assert sends == [], f"{prop} leaked an OSC message: {sends}"


@pytest.mark.parametrize(
    "args, expected",
    [
        (["dca", "1", "mute", "off"], "/dca/1/on 1"),
        (["dca", "1", "mute", "on"], "/dca/1/on 0"),
        (["dca", "1", "name", "Drums"], '/dca/1/config/name "Drums"'),
        (["dca", "1", "color", "3"], "/dca/1/config/color 3"),
    ],
)
def test_dca_supports_its_documented_properties(args, expected):
    result, sends = _osc(args)
    assert result.exit_code == 0, result.output
    assert sends == [expected]


@pytest.mark.parametrize(
    "prop, address",
    [
        ("eq", "/ch/01/eq/on"),
        ("gate", "/ch/01/gate/on"),
        ("comp", "/ch/01/dyn/on"),
    ],
)
def test_strip_still_routes_to_its_subobjects(prop, address):
    """The DCA fallback must not shadow the normal subobject path."""
    result, sends = _osc(["ch", "1", prop, "on"])
    assert result.exit_code == 0, result.output
    assert sends == [f"{address} 1"]


@pytest.mark.parametrize("channel", ["ch", "bus", "lr", "dca", "rtn"])
def test_type_is_rejected_where_it_does_not_exist(channel):
    """`type` has no subobject, so it used to bypass the existence check and
    set a plain Python attribute while reporting success."""
    args = [channel, "type", "5"] if channel == "lr" else [channel, "1", "type", "5"]
    result, sends = _osc(args)
    assert result.exit_code != 0
    assert "Property 'type' not available" in result.output
    assert sends == []


@pytest.mark.parametrize("channel", ["ch", "bus", "lr", "dca", "rtn"])
def test_reading_type_does_not_traceback(channel):
    """The read path raised an uncaught AttributeError."""
    args = [channel, "type"] if channel == "lr" else [channel, "1", "type"]
    result, _ = _osc(args)
    assert result.exit_code != 0
    assert "Traceback" not in result.output
    assert "Property 'type' not available" in result.output


def test_fx_type_still_works():
    result, sends = _osc(["fx", "1", "type", "5"])
    assert result.exit_code == 0, result.output
    assert sends == ["/fx/1/type 5"]


def test_section_missing_on_a_model_errors_cleanly():
    """An X32 has no `lr`; that used to be a raw AttributeError traceback."""
    result = CliRunner().invoke(
        cli, ["--model", "X32", "--dry-run", "--quiet", "lr", "mute", "on"]
    )
    assert result.exit_code != 0
    assert "Traceback" not in result.output
    assert "Main L/R is not available on the X32" in result.output


def test_reading_all_props_does_not_double_query():
    """`_get_channel_props` probed with hasattr, which reads over OSC on DCA."""
    result = CliRunner().invoke(cli, ["--dry-run", "--quiet", "dca", "1"])
    assert result.exit_code == 0, result.output
    queries = [
        line for line in result.output.splitlines() if "would query /dca/" in line
    ]
    assert len(queries) == len(set(queries)), queries


class TestBooleanValues:
    """`on|off|toggle` must mean what the help says."""

    def test_toggle_inverts_current_state(self):
        """Dry-run reads on=0 (muted), so `mute toggle` must unmute."""
        result, sends = _osc(["ch", "1", "mute", "toggle"])
        assert result.exit_code == 0, result.output
        assert sends == ["/ch/01/mix/on 1"]

    def test_mute_on_mutes(self):
        _, sends = _osc(["ch", "1", "mute", "on"])
        assert sends == ["/ch/01/mix/on 0"]

    def test_mute_off_unmutes(self):
        _, sends = _osc(["ch", "1", "mute", "off"])
        assert sends == ["/ch/01/mix/on 1"]

    def test_invalid_boolean_is_rejected(self):
        """`mute yes` used to be silently read as `mute on`."""
        result, sends = _osc(["ch", "1", "mute", "yes"])
        assert result.exit_code != 0
        assert "Invalid boolean value: yes" in result.output
        assert sends == []

    def test_toggle_reports_resulting_state(self):
        result = CliRunner().invoke(cli, ["--dry-run", "ch", "1", "mute", "toggle"])
        assert "mute = off" in result.output

    def test_phantom_reports_what_it_set(self):
        """It used to report a read-back, which in dry-run contradicted itself."""
        result = CliRunner().invoke(cli, ["--dry-run", "ch", "1", "phantom", "on"])
        assert result.exit_code == 0, result.output
        assert "phantom = on" in result.output


@pytest.mark.parametrize(
    "args, label",
    [
        (["ch", "99", "fader"], "Channel 99"),
        (["bus", "99", "fader"], "Bus 99"),
        (["dca", "99", "mute", "on"], "DCA 99"),
        (["fx", "99", "type", "1"], "FX 99"),
        (["rtn", "99", "fader"], "FX Return 99"),
    ],
)
def test_range_errors_name_the_right_thing(args, label):
    """Every family reported "Channel N out of range", whatever it addressed."""
    result, _ = _osc(args)
    assert result.exit_code != 0
    assert f"{label} out of range" in result.output


def test_inverted_range_is_rejected():
    """`ch 5-2` silently succeeded with an empty range and no output."""
    result, sends = _osc(["ch", "5-2", "mute", "on"])
    assert result.exit_code != 0
    assert "start 5 is above end 2" in result.output
    assert sends == []


def test_invalid_range_names_the_family():
    result, _ = _osc(["bus", "a-b", "fader", "0"])
    assert result.exit_code != 0
    assert "Invalid bus range" in result.output
