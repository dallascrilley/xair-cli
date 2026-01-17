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
