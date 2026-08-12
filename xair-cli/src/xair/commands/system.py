"""System commands (info, status, discover, meters, health)."""

import json
import time

import click

from xair.constants import EXIT_NOT_FOUND, EXIT_USAGE
from xair.context import pass_context, requires_connection
from xair.discover import DISCOVERY_PORT, discover_mixers
from xair.utils import level_bar


@click.command()
@pass_context
@requires_connection
def info(ctx):
    """Show mixer model, IP, and firmware info."""
    info_data = ctx.mixer.info_response
    data = {
        "ip": info_data[0] if len(info_data) > 0 else ctx.ip,
        "name": info_data[1] if len(info_data) > 1 else "Unknown",
        "model": info_data[2] if len(info_data) > 2 else ctx.model,
        "version": info_data[3] if len(info_data) > 3 else "Unknown",
    }
    ctx.output(data, f"{data['model']} @ {data['ip']} (v{data['version']})")


@click.command()
@click.option("--timeout", type=float, default=3.0, help="Discovery timeout in seconds")
@pass_context
def discover(ctx, timeout):
    """Find XAir/MR mixers on the network.

    Sends UDP broadcast to discover mixers. Results show IP, model, and name.

    \b
    EXAMPLES:
        xair discover              # Find mixers (3 second timeout)
        xair discover --timeout 5  # Wait longer for responses
    """
    # --dry-run promises no network traffic, and discovery is network traffic:
    # without this guard the command still put a UDP broadcast on the wire.
    if ctx.dry_run:
        ctx.output(
            {
                "status": "dry-run",
                "port": DISCOVERY_PORT,
                "timeout": timeout,
            },
            f"DRY RUN: would broadcast discovery on port {DISCOVERY_PORT}",
        )
        return

    mixers = discover_mixers(timeout=timeout)

    if not mixers:
        ctx.fail(
            "No mixers found",
            EXIT_NOT_FOUND,
            hints=[
                "Make sure the mixer is on and connected to the network",
                "Try a longer timeout: xair discover --timeout 10",
                "Specify IP directly if you know it: xair --ip 192.168.1.50 info",
            ],
        )

    if ctx.json_output:
        click.echo(json.dumps({"mixers": mixers}))
    elif ctx.plain_output:
        for m in mixers:
            click.echo(f"ip={m['ip']}")
            click.echo(f"model={m['model']}")
            click.echo(f"name={m['name']}")
    else:
        for m in mixers:
            click.echo(f'{m["ip"]:15s}  {m["model"]:5s}  "{m["name"]}"')

        # Show next steps if not quiet
        if not ctx.quiet and mixers:
            click.echo("\nNext steps:", err=True)
            click.echo(
                f"  xair config init --ip {mixers[0]['ip']} --model {mixers[0]['model']}",
                err=True,
            )
            click.echo(f"  xair --ip {mixers[0]['ip']} info", err=True)


@click.command()
@click.option(
    "--auto-discover",
    is_flag=True,
    help="Discover mixers automatically if IP is not configured.",
)
@click.option(
    "--discover-timeout",
    type=float,
    default=3.0,
    show_default=True,
    help="Discovery timeout in seconds.",
)
@click.option("--details", is_flag=True, help="Include timing details in output.")
@pass_context
def health(ctx, auto_discover, discover_timeout, details):
    """Run a read-only health check against the configured mixer."""
    # NOTE: health keeps manual connect/disconnect for timing measurements
    if ctx.dry_run:
        data = {
            "status": "dry-run",
            "ip": ctx.ip or "",
            "model": ctx.model,
        }
        human = (
            f"DRY RUN: would check {ctx.model} @ {ctx.ip}"
            if ctx.ip
            else f"DRY RUN: would check {ctx.model} (no IP configured)"
        )
        ctx.output(data, human)
        return

    discovered = None
    if not ctx.ip and auto_discover:
        capped_timeout = min(discover_timeout, ctx.timeout)
        mixers = discover_mixers(timeout=capped_timeout)
        if not mixers:
            ctx.fail(
                "No mixers found",
                EXIT_NOT_FOUND,
                hints=["Try: xair discover --timeout 10"],
            )
        discovered = mixers[0]
        ctx.ip = discovered.get("ip")
        ctx.model = discovered.get("model") or ctx.model

    if not ctx.ip:
        ctx.fail(
            "No mixer IP specified. Use --ip, XAIR_IP env var, or config file.",
            EXIT_USAGE,
            hints=["Use --auto-discover to find mixers automatically."],
        )

    connect_start = time.monotonic()
    ctx.connect()
    connect_ms = int((time.monotonic() - connect_start) * 1000)
    try:
        info_start = time.monotonic()
        info_data = ctx.mixer.info_response
        info_ms = int((time.monotonic() - info_start) * 1000)

        data = {
            "status": "ok",
            "ip": info_data[0] if len(info_data) > 0 else ctx.ip,
            "name": info_data[1] if len(info_data) > 1 else "Unknown",
            "model": info_data[2] if len(info_data) > 2 else ctx.model,
            "version": info_data[3] if len(info_data) > 3 else "Unknown",
            "connect": "ok",
            "info": "ok",
        }
        if discovered:
            data["discovered"] = True
        if details:
            data["timings_ms"] = {"connect": connect_ms, "info": info_ms}
    finally:
        ctx.disconnect()

    human = f"OK: {data['model']} @ {data['ip']} (v{data['version']})"
    ctx.output(data, human)


@click.command()
@pass_context
@requires_connection
def status(ctx):
    """Show mixer overview with channel names and levels."""
    channels = []
    for i, strip in enumerate(ctx.mixer.strip):
        name = strip.config.name or f"Ch {i + 1}"
        fader = strip.mix.fader
        muted = not strip.mix.on
        channels.append(
            {
                "channel": i + 1,
                "name": name,
                "fader": fader,
                "muted": muted,
            }
        )

    if ctx.json_output:
        click.echo(json.dumps({"channels": channels}))
        return

    if ctx.plain_output:
        for ch in channels:
            prefix = f"ch{ch['channel']}"
            click.echo(f"{prefix}.name={ch['name']}")
            click.echo(f"{prefix}.fader={ch['fader']}")
            click.echo(f"{prefix}.muted={ch['muted']}")
        return

    info_data = ctx.mixer.info_response
    model = info_data[2] if len(info_data) > 2 else ctx.model
    ip = info_data[0] if len(info_data) > 0 else ctx.ip
    click.echo(f"{model} @ {ip}")
    click.echo("-" * 40)
    for ch in channels:
        mute_str = " (muted)" if ch["muted"] else ""
        bar = level_bar(ch["fader"])
        click.echo(
            f"CH {ch['channel']:02d} [{ch['name'][:8]:8s}] {bar} {ch['fader']:+.1f} dB{mute_str}"
        )


@click.command("meters")
@click.option("--watch", is_flag=True, help="Continuously update (Ctrl-C to stop)")
@pass_context
@requires_connection
def meters_cmd(ctx, watch):
    """Show channel levels.

    Note: Meters require continuous polling and may not be accurate
    for brief snapshots.
    """
    if watch:
        # stderr: stdout must stay parseable under --json/--plain.
        if not ctx.quiet:
            click.echo("Press Ctrl-C to stop", err=True)
        import time

        try:
            while True:
                _show_meters(ctx)
                time.sleep(0.1)
                click.clear()
        except KeyboardInterrupt:
            pass
    else:
        _show_meters(ctx)


def _show_meters(ctx):
    """Display current meter levels in the active output mode."""
    channels = []
    for i, strip in enumerate(ctx.mixer.strip):
        channels.append(
            {
                "channel": i + 1,
                "name": strip.config.name or f"Ch {i + 1}",
                "fader": strip.mix.fader,
                "muted": not strip.mix.on,
            }
        )

    if ctx.json_output:
        click.echo(json.dumps({"channels": channels}))
        return

    for ch in channels:
        if ctx.plain_output:
            prefix = f"ch{ch['channel']}"
            click.echo(f"{prefix}.name={ch['name']}")
            click.echo(f"{prefix}.fader={ch['fader']}")
            click.echo(f"{prefix}.muted={ch['muted']}")
            continue
        mute_str = " M" if ch["muted"] else "  "
        bar = level_bar(ch["fader"], 20)
        click.echo(
            f"{ch['channel']:2d} {ch['name'][:8]:8s} {bar} {ch['fader']:+6.1f}{mute_str}"
        )
