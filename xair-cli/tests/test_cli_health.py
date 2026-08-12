"""Tests for health command."""

import json

from click.testing import CliRunner

from xair.main import cli


class TestHealthCommand:
    """Tests for xair health command."""

    def test_health_command_exists(self):
        """health command is registered."""
        runner = CliRunner()
        result = runner.invoke(cli, ["--help"])
        assert "health" in result.output

    def test_health_help(self):
        """health command has help text."""
        runner = CliRunner()
        result = runner.invoke(cli, ["health", "--help"])
        assert result.exit_code == 0
        assert "--auto-discover" in result.output

    def test_health_dry_run_json(self):
        """health respects --dry-run and outputs JSON."""
        runner = CliRunner()
        result = runner.invoke(cli, ["--json", "--dry-run", "health"])
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["status"] == "dry-run"


class TestHealthFailureOutput:
    """Regression tests: --json failures must stay JSON (D6b)."""

    def test_json_failure_without_ip_is_json(self):
        """`--json health --details` with no mixer emits a JSON error."""
        runner = CliRunner(env={"XAIR_IP": ""})
        result = runner.invoke(cli, ["--json", "health", "--details"])
        assert result.exit_code == 2
        data = json.loads(result.stdout)
        assert data["status"] == "error"
        assert "No mixer IP specified" in data["error"]
        assert data["hints"]

    def test_human_failure_keeps_plain_text(self):
        """Without --json the human-readable error is unchanged."""
        runner = CliRunner(env={"XAIR_IP": ""})
        result = runner.invoke(cli, ["health"])
        assert result.exit_code == 2
        assert "Error: No mixer IP specified" in result.output
        assert "--auto-discover" in result.output

    def test_plain_failure_is_key_value(self):
        """--plain failures use the key=value shape that mode promises."""
        runner = CliRunner(env={"XAIR_IP": ""})
        result = runner.invoke(cli, ["--plain", "health"])
        assert result.exit_code == 2
        assert "status=error" in result.output
        assert "error=No mixer IP specified" in result.output

    def test_plain_failure_keeps_the_hints(self):
        """--plain used to drop the remediation that JSON and human modes keep."""
        runner = CliRunner(env={"XAIR_IP": ""})
        result = runner.invoke(cli, ["--plain", "health"])
        assert "hint=Use --auto-discover to find mixers automatically." in result.output
