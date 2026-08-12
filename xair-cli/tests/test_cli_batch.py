"""Tests for batch command (Phase 5) and dispatch table (REF-006)."""

from click.testing import CliRunner

from xair.constants import ChannelType
from xair.commands.batch import BATCH_CHANNEL_COMMANDS
from xair.main import cli


class TestBatchCommand:
    """Tests for xair batch command."""

    def test_batch_command_exists(self):
        """batch command is registered."""
        runner = CliRunner()
        result = runner.invoke(cli, ["--help"])
        assert "batch" in result.output

    def test_batch_help(self):
        """batch command has help text."""
        runner = CliRunner()
        result = runner.invoke(cli, ["batch", "--help"])
        assert result.exit_code == 0
        assert "stdin" in result.output.lower() or "file" in result.output.lower()

    def test_batch_has_file_option(self):
        """batch command accepts --file option."""
        runner = CliRunner()
        result = runner.invoke(cli, ["batch", "--help"])
        assert "--file" in result.output or "-f" in result.output

    def test_batch_has_continue_on_error(self):
        """batch command accepts --continue-on-error option."""
        runner = CliRunner()
        result = runner.invoke(cli, ["batch", "--help"])
        assert "--continue-on-error" in result.output


class TestBatchChannelCommandsTable:
    """Tests for BATCH_CHANNEL_COMMANDS dispatch table (REF-006)."""

    def test_all_six_commands_exist(self):
        """All 6 batch channel commands are in the dispatch table."""
        expected = {"ch", "bus", "lr", "dca", "fx", "rtn"}
        assert set(BATCH_CHANNEL_COMMANDS.keys()) == expected

    def test_ch_maps_to_strip(self):
        """'ch' command maps to STRIP channel type (CLI alias)."""
        assert BATCH_CHANNEL_COMMANDS["ch"] == ChannelType.STRIP

    def test_bus_maps_to_bus(self):
        """'bus' command maps to BUS channel type."""
        assert BATCH_CHANNEL_COMMANDS["bus"] == ChannelType.BUS

    def test_lr_maps_to_lr(self):
        """'lr' command maps to LR channel type."""
        assert BATCH_CHANNEL_COMMANDS["lr"] == ChannelType.LR

    def test_dca_maps_to_dca(self):
        """'dca' command maps to DCA channel type."""
        assert BATCH_CHANNEL_COMMANDS["dca"] == ChannelType.DCA

    def test_fx_maps_to_fx(self):
        """'fx' command maps to FX channel type."""
        assert BATCH_CHANNEL_COMMANDS["fx"] == ChannelType.FX

    def test_rtn_maps_to_fxreturn(self):
        """'rtn' command maps to FXRETURN channel type (CLI alias)."""
        assert BATCH_CHANNEL_COMMANDS["rtn"] == ChannelType.FXRETURN

    def test_values_are_channel_type_enum(self):
        """All values in the dispatch table are ChannelType enum members."""
        for cmd, channel_type in BATCH_CHANNEL_COMMANDS.items():
            assert isinstance(channel_type, ChannelType), (
                f"Command '{cmd}' maps to {type(channel_type)}, not ChannelType"
            )


class TestBatchExitCode:
    """--continue-on-error must still report that something failed."""

    def _run(self, lines, *flags):
        from click.testing import CliRunner
        from xair.main import cli

        return CliRunner().invoke(
            cli, ["--dry-run", "--quiet", "batch", *flags], input="".join(lines)
        )

    def test_continue_on_error_still_exits_nonzero(self):
        result = self._run(["bogus 1 2\n", "ch 1 mute on\n"], "--continue-on-error")
        assert result.exit_code != 0
        assert "1 line(s) failed" in result.output

    def test_continue_on_error_runs_every_line(self):
        result = self._run(["bogus 1 2\n", "ch 1 mute on\n"], "--continue-on-error")
        assert "/ch/01/mix/on" in result.output

    def test_all_good_lines_exit_zero(self):
        result = self._run(["ch 1 mute on\n", "bus 1 fader 0\n"], "--continue-on-error")
        assert result.exit_code == 0, result.output

    def test_default_stops_at_first_error(self):
        result = self._run(["bogus 1 2\n", "ch 1 mute on\n"])
        assert result.exit_code != 0
        assert "/ch/01/mix/on" not in result.output
