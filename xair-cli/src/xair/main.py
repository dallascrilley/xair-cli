"""xair CLI - Control Behringer XAir/Midas MR mixers from the command line.

USAGE:
    xair [OPTIONS] COMMAND [ARGS]...

EXAMPLES:
    xair info                     # Show mixer info
    xair ch 1 fader -6            # Set channel 1 fader to -6 dB
    xair ch 1 mute on             # Mute channel 1
    xair bus 1 fader 0            # Set bus 1 to unity
    xair scene load 1             # Load scene 1
    xair status                   # Show mixer overview

Need help? Report issues at: https://github.com/dallascrilley/xair-cli/issues
"""

import sys
from pathlib import Path

import click

from xair.config import ConfigError, load_config
from xair.constants import EXIT_ERROR, EXIT_NOT_FOUND, EXIT_USAGE
from xair.context import pass_context
from xair.version import get_version

# Import commands
from xair.commands.channel import bus_cmd, channel_cmd, dca_cmd, fx_cmd, lr_cmd, rtn_cmd
from xair.commands.scene import scene
from xair.commands.system import discover, health, info, meters_cmd, status
from xair.commands.batch import batch_cmd
from xair.commands.raw import raw_cmd
from xair.commands.config_cmd import config
from xair.commands.completion import completion_cmd
from xair.commands.docs_cmd import docs


@click.group()
@click.option("--ip", envvar="XAIR_IP", help="Mixer IP address")
@click.option(
    "--model",
    envvar="XAIR_MODEL",
    default="XR18",
    type=click.Choice(["XR18", "XR16", "XR12", "MR18", "X32"]),
    help="Mixer model",
)
@click.option("--json", "json_output", is_flag=True, help="Output as JSON")
@click.option(
    "--plain", "plain_output", is_flag=True, help="Output as plain key=value pairs"
)
@click.option("-q", "--quiet", is_flag=True, help="Suppress non-essential output")
@click.option(
    "--no-color", is_flag=True, envvar="NO_COLOR", help="Disable colored output"
)
@click.option("-v", "--verbose", is_flag=True, help="Show debug information")
@click.option(
    "--timeout",
    type=float,
    default=5.0,
    envvar="XAIR_TIMEOUT",
    help="Connection timeout in seconds",
)
@click.option("--dry-run", is_flag=True, help="Preview commands without sending")
@click.option(
    "--config",
    "config_path",
    type=click.Path(path_type=Path),
    help="Config file path (need not exist yet for 'xair config init')",
)
@click.version_option(version=get_version(), prog_name="xair")
@pass_context
def cli(
    ctx,
    ip,
    model,
    json_output,
    plain_output,
    quiet,
    no_color,
    verbose,
    timeout,
    dry_run,
    config_path,
):
    """Control Behringer XAir/Midas MR mixers from the command line."""
    # Output mode first: a --config failure below must render in the mode the
    # user asked for, with the same exit code every other command uses.
    ctx.json_output = json_output
    ctx.plain_output = plain_output
    ctx.quiet = quiet

    # The `config` commands exist to create and inspect the config file, so
    # they must stay usable when it is missing or broken. Every other command
    # needs a readable config and fails loudly.
    managing_config = click.get_current_context().invoked_subcommand == "config"

    if config_path is not None and not config_path.exists() and not managing_config:
        ctx.fail(
            f"Config file not found: {config_path}",
            EXIT_NOT_FOUND,
            hints=[f"Create it with: xair --config {config_path} config init"],
        )

    cfg: dict[str, object] = {}
    try:
        cfg = load_config(config_path)
    except ConfigError as e:
        if not managing_config:
            ctx.fail(
                str(e), EXIT_USAGE, hints=["Fix the file, or point --config elsewhere."]
            )
        # `config show` prints it, `config init --force` overwrites it.
        ctx.config_error = str(e)

    conn = cfg.get("connection", {})
    if not isinstance(conn, dict):  # pragma: no cover - load_config validates
        conn = {}

    ctx.config_path = config_path
    ctx.ip = ip or conn.get("ip")
    ctx.model = model or conn.get("model", "XR18")
    ctx.no_color = no_color
    ctx.verbose = verbose
    ctx.timeout = timeout
    ctx.dry_run = dry_run


# Register commands
cli.add_command(info)
cli.add_command(discover)
cli.add_command(health)
cli.add_command(status)
cli.add_command(channel_cmd)
cli.add_command(bus_cmd)
cli.add_command(lr_cmd)
cli.add_command(dca_cmd)
cli.add_command(fx_cmd)
cli.add_command(rtn_cmd)
cli.add_command(scene)
cli.add_command(raw_cmd)
cli.add_command(meters_cmd)
cli.add_command(batch_cmd)
cli.add_command(config)
cli.add_command(completion_cmd)
cli.add_command(docs)


def main():
    """Entry point for CLI."""
    try:
        cli(standalone_mode=False)
    except click.ClickException as e:
        e.show()
        sys.exit(EXIT_USAGE if "usage" in str(e).lower() else EXIT_ERROR)
    except click.Abort:
        sys.exit(130)


if __name__ == "__main__":
    main()
