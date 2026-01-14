"""Configuration management commands."""

from pathlib import Path

import click

from xair.config import CONFIG_PATHS, DEFAULT_CONFIG


@click.group()
def config():
    """Manage configuration."""
    pass


@config.command("show")
def config_show():
    """Show active configuration.

    Displays the loaded configuration file and its contents.
    """
    for path in CONFIG_PATHS:
        if path.exists():
            click.echo(f"Config loaded from: {path}")
            click.echo("-" * 40)
            with open(path) as f:
                click.echo(f.read())
            return

    click.echo("No config file found. Searched:")
    for path in CONFIG_PATHS:
        click.echo(f"  {path}")


@config.command("init")
@click.option(
    "--path",
    type=click.Path(),
    default="~/.config/xair/config.toml",
    help="Config file path",
)
@click.option("-f", "--force", is_flag=True, help="Overwrite existing file")
def config_init(path, force):
    """Create a default configuration file.

    \b
    EXAMPLES:
        xair config init                        # Create in default location
        xair config init --path ./xair.toml    # Create in current directory
    """
    config_path = Path(path).expanduser()

    if config_path.exists() and not force:
        if not click.confirm(f"{config_path} exists. Overwrite?"):
            raise click.Abort()

    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(DEFAULT_CONFIG)
    click.echo(f"Created {config_path}")
