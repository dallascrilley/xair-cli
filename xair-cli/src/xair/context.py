"""CLI context for shared state and output formatting."""

import json
import sys
from functools import wraps
from pathlib import Path
from typing import NoReturn, Optional, Sequence, TYPE_CHECKING

import click

import xair_api
from xair_api.errors import XAirRemoteConnectionTimeoutError, XAirRemoteError

from xair.constants import EXIT_CONNECTION, EXIT_TIMEOUT, EXIT_USAGE
from xair.dryrun import build_dry_run_mixer


if TYPE_CHECKING:
    from xair_api.xair import XAirRemote


def requires_connection(func):
    """Decorator that handles connect/disconnect boilerplate for commands.

    Usage:
        @click.command()
        @pass_context
        @requires_connection
        def my_command(ctx):
            # ctx.mixer is now connected and will auto-disconnect
            ...
    """

    @wraps(func)
    def wrapper(ctx, *args, **kwargs):
        ctx.connect()
        try:
            return func(ctx, *args, **kwargs)
        finally:
            ctx.disconnect()

    return wrapper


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
        self.config_path: Optional[Path] = None
        #: Set when a config file exists but could not be parsed. Only the
        #: `config` commands run in that state, so they can report or repair it.
        self.config_error: Optional[str] = None
        self.mixer: Optional["XAirRemote"] = None

    def connect(self) -> None:
        """Connect to the mixer, or build a preview mixer in dry-run mode."""
        if self.dry_run:
            if not self.quiet:
                target = f" @ {self.ip}" if self.ip else " (no IP configured)"
                click.echo(
                    f"Dry-run mode: nothing is sent to {self.model}{target}",
                    err=True,
                )
            # A dry-run mixer is a real object graph over a recording
            # transport, so commands can preview without a live mixer.
            self.mixer = build_dry_run_mixer(self.model, self.ip)
            return

        if not self.ip:
            self.fail(
                "No mixer IP specified. Use --ip, XAIR_IP env var, or config file.",
                EXIT_USAGE,
                hints=[
                    "xair discover              # Find mixers on network",
                    "xair config init           # Create config file",
                    "xair --ip 192.168.1.50 info  # Specify IP directly",
                ],
            )

        try:
            # Show progress message before blocking network call
            if not self.quiet:
                click.echo(f"Connecting to {self.model} at {self.ip}...", err=True)

            self.mixer = xair_api.connect(self.model, ip=self.ip)
            self.mixer.__enter__()

            if self.verbose:
                click.echo("✓ Connected", err=True)
        except XAirRemoteConnectionTimeoutError as e:
            self.fail(
                f"Connection timeout: {e.ip}:{e.port}",
                EXIT_TIMEOUT,
                hints=[
                    "Is the mixer on and connected to the network?",
                    "Try: xair discover --timeout 10",
                ],
            )
        except XAirRemoteError as e:
            self.fail(
                f"Connection failed: {e}",
                EXIT_CONNECTION,
                hints=["Check mixer IP and network connection."],
            )

    def disconnect(self) -> None:
        """Disconnect from the mixer."""
        if self.mixer:
            self.mixer.__exit__(None, None, None)

    def fail(
        self,
        message: str,
        exit_code: int,
        hints: Optional[Sequence[str]] = None,
    ) -> NoReturn:
        """Report a fatal error and exit, honouring the active output mode.

        In ``--json`` mode the error is a JSON object on stdout so a script
        gets one parseable document whether the command succeeded or not.
        Human and plain modes keep the existing stderr text plus hints.
        """
        hint_list = list(hints or [])
        if self.json_output:
            payload: dict[str, object] = {"status": "error", "error": message}
            if hint_list:
                payload["hints"] = hint_list
            click.echo(json.dumps(payload))
        elif self.plain_output:
            click.echo("status=error", err=True)
            click.echo(f"error={message}", err=True)
            for hint in hint_list:
                click.echo(f"hint={hint}", err=True)
        else:
            click.echo(f"Error: {message}", err=True)
            for hint in hint_list:
                click.echo(hint, err=True)
        sys.exit(exit_code)

    def changed(self, data: dict[str, object], human: str) -> None:
        """Confirm a state change in the active output mode.

        Set operations used to print human text to stdout even under
        ``--json``, which broke stdout for machine consumers. JSON mode now
        emits one document per affected target, so `xair --json ch 1-4 fader
        -6` is parseable line by line.
        """
        if self.quiet:
            return
        if self.json_output:
            click.echo(json.dumps(data))
        elif self.plain_output:
            for key, value in data.items():
                if key != "unit":  # Skip metadata in plain mode
                    click.echo(f"{key}={value}")
        else:
            click.echo(human)

    def output(
        self, data: dict[str, object], human_format: Optional[str] = None
    ) -> None:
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

    def success(
        self, label: str, old_value=None, new_value=None, unit: str = ""
    ) -> None:
        """Show success feedback for state changes (human-readable only)."""
        if self.quiet or self.json_output or self.plain_output:
            return

        checkmark = "✓" if not self.no_color else "[OK]"

        if old_value is not None and new_value is not None:
            # Show transition: old → new
            unit_str = f" {unit}" if unit else ""
            click.echo(
                f"{checkmark} {label}: {old_value}{unit_str} → {new_value}{unit_str}",
                err=True,
            )
        elif new_value is not None:
            # Show new value only
            unit_str = f" {unit}" if unit else ""
            click.echo(f"{checkmark} {label}: {new_value}{unit_str}", err=True)
        else:
            # Generic success
            click.echo(f"{checkmark} {label}", err=True)


pass_context = click.make_pass_decorator(Context, ensure=True)
