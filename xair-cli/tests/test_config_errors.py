"""Regression tests: a bad config file must not produce a traceback.

`load_config` called tomllib directly, so a corrupt config file surfaced as a
raw TOMLDecodeError traceback in every output mode — the same cold-user
failure shape as the --dry-run crash, just one step earlier.
"""

import json

import pytest
from click.testing import CliRunner

from xair.config import ConfigError, load_config
from xair.main import cli

BAD_TOML = "this is not = = valid toml [[[\n"


def test_load_config_raises_a_typed_error(tmp_path):
    bad = tmp_path / "bad.toml"
    bad.write_text(BAD_TOML)
    with pytest.raises(ConfigError) as exc:
        load_config(bad)
    assert "Invalid TOML" in str(exc.value)


def test_cli_reports_a_clean_error(tmp_path):
    bad = tmp_path / "bad.toml"
    bad.write_text(BAD_TOML)
    result = CliRunner().invoke(cli, ["--config", str(bad), "info"])
    assert result.exit_code == 2
    assert "Traceback" not in result.output
    assert "Invalid TOML" in result.output


def test_cli_reports_it_as_json(tmp_path):
    bad = tmp_path / "bad.toml"
    bad.write_text(BAD_TOML)
    result = CliRunner().invoke(cli, ["--json", "--config", str(bad), "info"])
    assert result.exit_code == 2
    payload = json.loads(result.stdout)
    assert payload["status"] == "error"
    assert "Invalid TOML" in payload["error"]


def test_valid_config_still_loads(tmp_path):
    good = tmp_path / "good.toml"
    good.write_text('[connection]\nip = "10.0.0.5"\n')
    assert load_config(good) == {"connection": {"ip": "10.0.0.5"}}


@pytest.mark.parametrize(
    "content, expected",
    [
        ('connection = "not a table"\n', "must be a table"),
        ("connection = 5\n", "must be a table"),
        ('defaults = "nope"\n', "must be a table"),
    ],
)
def test_wrong_shape_is_a_clean_error(tmp_path, content, expected):
    """Valid TOML of the wrong shape used to be an AttributeError traceback."""
    cfg = tmp_path / "weird.toml"
    cfg.write_text(content)
    for mode in ([], ["--json"], ["--plain"]):
        result = CliRunner().invoke(cli, [*mode, "--config", str(cfg), "info"])
        assert result.exit_code == 2, result.output
        assert "Traceback" not in result.output
        assert expected in result.output


def test_non_utf8_config_is_a_clean_error(tmp_path):
    """tomllib raises UnicodeDecodeError, which is not an OSError."""
    cfg = tmp_path / "binary.toml"
    cfg.write_bytes(b"\x00\xff\xfe\x00binary")
    result = CliRunner().invoke(cli, ["--json", "--config", str(cfg), "info"])
    assert result.exit_code == 2
    assert "Traceback" not in result.output
    assert "not valid UTF-8" in json.loads(result.stdout)["error"]


def test_config_commands_can_repair_a_corrupt_file(tmp_path):
    """The tool must stay usable on the very file you need to fix."""
    cfg = tmp_path / "broken.toml"
    cfg.write_text(BAD_TOML)

    shown = CliRunner().invoke(cli, ["--config", str(cfg), "config", "show"])
    assert shown.exit_code == 0, shown.output
    assert BAD_TOML.strip() in shown.stdout
    assert "Warning:" in shown.output

    fixed = CliRunner().invoke(
        cli,
        [
            "--config",
            str(cfg),
            "config",
            "init",
            "--ip",
            "10.0.0.8",
            "--model",
            "XR18",
            "--force",
        ],
    )
    assert fixed.exit_code == 0, fixed.output
    assert 'ip = "10.0.0.8"' in cfg.read_text()

    after = CliRunner().invoke(
        cli, ["--json", "--config", str(cfg), "--dry-run", "health"]
    )
    assert after.exit_code == 0, after.output
