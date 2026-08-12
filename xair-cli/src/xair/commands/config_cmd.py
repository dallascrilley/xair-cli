"""Configuration management commands."""

import json
from pathlib import Path

import click

from xair.config import CONFIG_PATHS
from xair.constants import EXIT_NOT_FOUND
from xair.context import pass_context

DEFAULT_CONFIG_PATH = Path("~/.config/xair/config.toml")


@click.group()
def config():
    """Manage configuration."""
    pass


@config.command("show")
@pass_context
def config_show(ctx):
    """Show active configuration.

    Displays the loaded configuration file and its contents. An explicit
    global --config path is reported as-is rather than silently falling back
    to the default search paths.
    """
    if ctx.config_path is not None:
        if not ctx.config_path.exists():
            ctx.fail(
                f"Config file not found: {ctx.config_path}",
                EXIT_NOT_FOUND,
                hints=[f"Create it with: xair --config {ctx.config_path} config init"],
            )
        _show_file(ctx, ctx.config_path)
        return

    for path in CONFIG_PATHS:
        if path.exists():
            _show_file(ctx, path)
            return

    searched = [str(p) for p in CONFIG_PATHS]
    if ctx.json_output:
        click.echo(json.dumps({"status": "not_found", "searched": searched}))
        return
    if ctx.plain_output:
        click.echo("status=not_found")
        for path in searched:
            click.echo(f"searched={path}")
        return

    click.echo("No config file found. Searched:")
    for path in searched:
        click.echo(f"  {path}")
    click.echo("\nCreate config: xair config init")


def _show_file(ctx, path: Path) -> None:
    """Render a config file in the active output mode."""
    try:
        content = path.read_text()
    except (OSError, UnicodeDecodeError) as e:
        ctx.fail(f"Cannot read {path}: {e}", EXIT_NOT_FOUND)
    if ctx.config_error and not ctx.quiet:
        click.echo(f"Warning: {ctx.config_error}", err=True)
    if ctx.json_output:
        click.echo(json.dumps({"path": str(path), "content": content}))
        return
    if ctx.plain_output:
        click.echo(f"path={path}")
        return
    click.echo(f"Config loaded from: {path}")
    click.echo("-" * 40)
    click.echo(content)


@config.command("init")
@click.option(
    "--path",
    type=click.Path(),
    help="Config file path (default: ~/.config/xair/config.toml)",
)
@click.option("--ip", help="Mixer IP address")
@click.option(
    "--model",
    type=click.Choice(["XR18", "XR16", "XR12", "MR18", "X32"]),
    help="Mixer model",
)
@click.option("-f", "--force", is_flag=True, help="Overwrite existing file")
@pass_context
def config_init(ctx, path, ip, model, force):
    """Create a configuration file (interactive or with flags).

    The target path is --path, else the global --config path, else
    ~/.config/xair/config.toml.

    \b
    EXAMPLES:
        xair config init                         # Interactive prompts
        xair config init --ip 192.168.1.50       # Specify IP only
        xair config init --ip 192.168.1.50 --model XR18  # Full config
        xair config init --path ./xair.toml      # Custom location
        xair --config ./xair.toml config init    # Same, via the global flag
    """
    # Interactive mode: prompt for missing values. Prompts go to stderr so
    # stdout stays a single machine-readable document under --json/--plain.
    if not ip:
        ip = click.prompt("Mixer IP address", default="192.168.1.50", err=True)
    if not model:
        model = click.prompt(
            "Mixer model",
            type=click.Choice(["XR18", "XR16", "XR12", "MR18", "X32"]),
            default="XR18",
            err=True,
        )

    # Build config content
    config_content = f"""[connection]
ip = "{ip}"
model = "{model}"
"""

    # Determine path: --path wins, then the global --config, then the default.
    target = path or ctx.config_path or DEFAULT_CONFIG_PATH
    config_path = Path(target).expanduser()

    # Check if exists
    if config_path.exists() and not force:
        if not click.confirm(f"{config_path} exists. Overwrite?", err=True):
            click.echo("Aborted.", err=True)
            raise click.Abort()

    # Write file
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(config_content)

    # The written path is the result, not a confirmation, so it survives
    # --quiet: a script needs to know where the file landed.
    ctx.output(
        {"action": "init", "path": str(config_path), "ip": ip, "model": model},
        f"\u2713 Config saved to {config_path}\n\nTest connection:\n  xair info",
    )
