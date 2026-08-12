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
