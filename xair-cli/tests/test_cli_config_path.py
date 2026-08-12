"""Regression tests for the global --config flag (D6a).

`--config` used to be `click.Path(exists=True)`, so bootstrapping a new file
with `xair --config ./new.toml config init` failed before the command ran.
"""

import json

from click.testing import CliRunner

from xair.main import cli


def test_config_init_accepts_a_nonexistent_global_config_path(tmp_path):
    """The global --config path is the target for `config init`."""
    target = tmp_path / "nested" / "xair.toml"
    result = CliRunner().invoke(
        cli,
        [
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
    assert target.exists()
    assert 'ip = "10.0.0.1"' in target.read_text()


def test_explicit_path_option_still_wins(tmp_path):
    """--path overrides the global --config target."""
    global_path = tmp_path / "global.toml"
    explicit = tmp_path / "explicit.toml"
    result = CliRunner().invoke(
        cli,
        [
            "--config",
            str(global_path),
            "config",
            "init",
            "--path",
            str(explicit),
            "--ip",
            "10.0.0.2",
            "--model",
            "XR18",
        ],
    )
    assert result.exit_code == 0, result.output
    assert explicit.exists()
    assert not global_path.exists()


def test_missing_config_is_still_an_error_for_other_commands(tmp_path):
    """A typo'd --config must not be silently ignored."""
    missing = tmp_path / "typo.toml"
    result = CliRunner().invoke(cli, ["--config", str(missing), "info"])
    assert result.exit_code == 4
    assert "Config file not found" in result.output


def test_missing_config_uses_one_exit_code_everywhere(tmp_path):
    """`config show` and other commands must agree on the failure contract."""
    missing = tmp_path / "typo.toml"
    codes = {
        cmd[0]: CliRunner().invoke(cli, ["--config", str(missing), *cmd]).exit_code
        for cmd in (["info"], ["ch", "1", "fader"], ["config", "show"])
    }
    assert set(codes.values()) == {4}, codes


def test_missing_config_reports_json_when_asked(tmp_path):
    """The failure must render in the requested output mode."""
    missing = tmp_path / "typo.toml"
    result = CliRunner().invoke(cli, ["--json", "--config", str(missing), "info"])
    assert result.exit_code == 4
    payload = json.loads(result.stdout)
    assert payload["status"] == "error"
    assert "Config file not found" in payload["error"]


def test_config_show_reports_the_explicit_path(tmp_path):
    """`config show` must not silently fall back to the default search paths."""
    missing = tmp_path / "typo.toml"
    result = CliRunner().invoke(cli, ["--config", str(missing), "config", "show"])
    assert result.exit_code != 0
    assert f"Config file not found: {missing}" in result.output
    assert "Searched:" not in result.output


def test_config_show_displays_the_explicit_file(tmp_path):
    cfg = tmp_path / "xair.toml"
    cfg.write_text('[connection]\nip = "10.0.0.7"\n')
    result = CliRunner().invoke(cli, ["--config", str(cfg), "config", "show"])
    assert result.exit_code == 0, result.output
    assert f"Config loaded from: {cfg}" in result.output
    assert "10.0.0.7" in result.output


def test_existing_config_is_loaded(tmp_path):
    """A real config file still supplies the connection settings."""
    cfg = tmp_path / "xair.toml"
    cfg.write_text('[connection]\nip = "10.0.0.9"\nmodel = "XR18"\n')
    result = CliRunner().invoke(
        cli, ["--config", str(cfg), "--json", "--dry-run", "health"]
    )
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["ip"] == "10.0.0.9"
