"""Batch command execution."""

import shlex
import sys

import click

from xair.constants import EXIT_ERROR, ChannelType
from xair.context import pass_context, requires_connection
from xair.utils import parse_channel_spec
from xair.commands.channel import _channel_control, CHANNEL_CONFIGS


# Dispatch table: maps batch command string -> ChannelType
# Note: "ch" maps to STRIP, "rtn" maps to FXRETURN (CLI aliases)
BATCH_CHANNEL_COMMANDS: dict[str, ChannelType] = {
    "ch": ChannelType.STRIP,
    "bus": ChannelType.BUS,
    "lr": ChannelType.LR,
    "dca": ChannelType.DCA,
    "fx": ChannelType.FX,
    "rtn": ChannelType.FXRETURN,
}


@click.command("batch")
@click.option(
    "-f",
    "--file",
    "input_file",
    type=click.File("r"),
    default="-",
    help="Command file (default: stdin)",
)
@click.option("--continue-on-error", is_flag=True, help="Continue after errors")
@pass_context
@requires_connection
def batch_cmd(ctx, input_file, continue_on_error):
    """Execute commands from file or stdin.

    Each line is a command (same syntax as CLI). Lines starting with # are
    comments. Blank lines are ignored.

    \b
    EXAMPLES:
        echo "ch 1 mute on" | xair batch
        xair batch -f soundcheck.txt
        xair batch --continue-on-error < commands.txt
    """
    failures = 0
    for line_num, line in enumerate(input_file, 1):
        line = line.strip()

        if not line or line.startswith("#"):
            continue

        try:
            args = shlex.split(line)
            if not args:
                continue

            _execute_batch_line(ctx, args)

        except Exception as e:
            failures += 1
            click.echo(f"Line {line_num}: {e}", err=True)
            if not continue_on_error:
                sys.exit(EXIT_ERROR)

    # --continue-on-error means "run every line", not "pretend it worked":
    # a caller must still be able to tell that something failed.
    if failures:
        click.echo(f"{failures} line(s) failed", err=True)
        sys.exit(EXIT_ERROR)


def _execute_batch_line(ctx, args: list):
    """Execute a single batch command line.

    Supports: ch, bus, lr, dca, fx, rtn, raw commands.
    Supports multi-channel specs (1-4, 1,3,5, all).
    """
    if not args:
        return

    cmd = args[0]
    cmd_args = args[1:]

    # Handle channel commands via dispatch table
    if cmd in BATCH_CHANNEL_COMMANDS:
        channel_type = BATCH_CHANNEL_COMMANDS[cmd]
        config = CHANNEL_CONFIGS[channel_type]

        if config.requires_num:
            # Commands like ch, bus, dca, fx, rtn need a channel specifier
            if len(cmd_args) < 1:
                raise click.ClickException(f"{cmd} requires a channel specifier")
            collection = getattr(ctx.mixer, config.mixer_attr)
            channels = parse_channel_spec(
                cmd_args[0], len(collection), config.display_name
            )
            for ch_num in channels:
                _channel_control(ctx, channel_type, ch_num, tuple(cmd_args[1:]))
        else:
            # LR command - no channel specifier needed
            _channel_control(ctx, channel_type, None, tuple(cmd_args))
        return

    # Handle raw command (special case - direct OSC access)
    if cmd == "raw" and len(cmd_args) >= 1:
        _execute_raw_command(ctx, cmd_args)
        return

    raise click.ClickException(f"Unknown command: {cmd}")


def _execute_raw_command(ctx, cmd_args: list):
    """Execute a raw OSC command."""
    path = cmd_args[0]
    value = cmd_args[1] if len(cmd_args) > 1 else None

    if value is not None:
        # Try to convert value to appropriate type
        try:
            if "." in value:
                value = float(value)
            else:
                value = int(value)
        except ValueError:
            pass  # Keep as string
        ctx.mixer.send(path, value)
        verb = "Would send" if ctx.dry_run else "Sent"
        ctx.changed(
            {"path": path, "value": value, "dry_run": ctx.dry_run},
            f"{verb}: {path} {value}",
        )
    else:
        result = list(ctx.mixer.query(path))
        ctx.output({"path": path, "value": result}, f"{path} = {result}")
