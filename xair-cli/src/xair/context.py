"""CLI context for shared state and output formatting."""

import json
import sys
from typing import Optional

import click

import xair_api
from xair_api.errors import XAirRemoteConnectionTimeoutError, XAirRemoteError

from xair.constants import EXIT_CONNECTION, EXIT_TIMEOUT, EXIT_USAGE


class Context:
    """Shared context for CLI commands."""

    def __init__(self):
        self.ip: Optional[str] = None
        self.model: str = "XR18"
        self.json_output: bool = False
        self.plain_output: bool = False
        self.quiet: bool = False
        self.no_color: bool = False
        self.verbose: bool = False
        self.timeout: float = 5.0
        self.dry_run: bool = False
        self.mixer = None

    def connect(self):
        """Connect to the mixer."""
        if self.dry_run:
            if self.verbose:
                click.echo("Dry-run mode: skipping connection", err=True)
            return

        if not self.ip:
            click.echo(
                "Error: No mixer IP specified. Use --ip, XAIR_IP env var, or config file.",
                err=True,
            )
            sys.exit(EXIT_USAGE)
        try:
            if self.verbose:
                click.echo(f"Connecting to {self.model} at {self.ip}...", err=True)
            self.mixer = xair_api.connect(self.model, ip=self.ip)
            self.mixer.__enter__()
        except XAirRemoteConnectionTimeoutError as e:
            click.echo(f"Error: Connection timeout: {e.ip}:{e.port}", err=True)
            sys.exit(EXIT_TIMEOUT)
        except XAirRemoteError as e:
            click.echo(f"Error: Connection failed: {e}", err=True)
            sys.exit(EXIT_CONNECTION)

    def disconnect(self):
        """Disconnect from the mixer."""
        if self.mixer:
            self.mixer.__exit__(None, None, None)

    def output(self, data: dict, human_format: str = None):
        """Output data in JSON, plain, or human-readable format."""
        if self.json_output:
            click.echo(json.dumps(data))
        elif self.plain_output:
            for key, value in data.items():
                if key != "unit":  # Skip metadata in plain mode
                    click.echo(f"{key}={value}")
        elif human_format:
            click.echo(human_format)
        else:
            for key, value in data.items():
                click.echo(f"{key}: {value}")


pass_context = click.make_pass_decorator(Context, ensure=True)
