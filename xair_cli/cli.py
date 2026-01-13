"""
xair CLI - Control Behringer XAir/Midas MR mixers from the command line.

USAGE:
    xair [OPTIONS] COMMAND [ARGS]...

EXAMPLES:
    xair info                     # Show mixer info
    xair ch 1 fader -6            # Set channel 1 fader to -6 dB
    xair ch 1 mute on             # Mute channel 1
    xair bus 1 fader 0            # Set bus 1 to unity
    xair scene load 1             # Load scene 1
    xair status                   # Show mixer overview
"""

import json
import sys
from pathlib import Path
from typing import Optional

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

import click

import xair_api
from xair_api.errors import XAirRemoteConnectionTimeoutError, XAirRemoteError

# Exit codes
EXIT_SUCCESS = 0
EXIT_ERROR = 1
EXIT_USAGE = 2
EXIT_CONNECTION = 3
EXIT_NOT_FOUND = 4

# Default config paths (XDG)
CONFIG_PATHS = [
    Path.cwd() / "xair.toml",
    Path.cwd() / "config.toml",
    Path.home() / ".config" / "xair" / "config.toml",
]


def load_config(config_path: Optional[Path] = None) -> dict:
    """Load configuration from TOML file."""
    paths = [config_path] if config_path else CONFIG_PATHS
    for path in paths:
        if path and path.exists():
            with open(path, "rb") as f:
                return tomllib.load(f)
    return {}


class Context:
    """Shared context for CLI commands."""

    def __init__(self):
        self.ip: Optional[str] = None
        self.model: str = "XR18"
        self.json_output: bool = False
        self.quiet: bool = False
        self.mixer = None

    def connect(self):
        """Connect to the mixer."""
        if not self.ip:
            raise click.ClickException(
                "No mixer IP specified. Use --ip, XAIR_IP env var, or config file."
            )
        try:
            self.mixer = xair_api.connect(self.model, ip=self.ip)
            self.mixer.__enter__()
        except XAirRemoteConnectionTimeoutError as e:
            raise click.ClickException(f"Connection timeout: {e.ip}:{e.port}")
        except XAirRemoteError as e:
            raise click.ClickException(f"Connection error: {e}")

    def disconnect(self):
        """Disconnect from the mixer."""
        if self.mixer:
            self.mixer.__exit__(None, None, None)

    def output(self, data: dict, human_format: str = None):
        """Output data in JSON or human-readable format."""
        if self.json_output:
            click.echo(json.dumps(data))
        elif human_format:
            click.echo(human_format)
        else:
            for key, value in data.items():
                click.echo(f"{key}: {value}")


pass_context = click.make_pass_decorator(Context, ensure=True)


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
@click.option("-q", "--quiet", is_flag=True, help="Suppress non-essential output")
@click.option("--config", type=click.Path(exists=True), help="Config file path")
@click.version_option(version="1.0.0", prog_name="xair")
@pass_context
def cli(ctx, ip, model, json_output, quiet, config):
    """Control Behringer XAir/Midas MR mixers from the command line."""
    # Load config file
    cfg = load_config(Path(config) if config else None)
    conn = cfg.get("connection", {})

    # Apply settings (flags > env > config)
    ctx.ip = ip or conn.get("ip")
    ctx.model = model or conn.get("model", "XR18")
    ctx.json_output = json_output
    ctx.quiet = quiet


# --------------------------------------------------------------------------
# Info command
# --------------------------------------------------------------------------
@cli.command()
@pass_context
def info(ctx):
    """Show mixer model, IP, and firmware info."""
    ctx.connect()
    try:
        info_data = ctx.mixer.info_response
        data = {
            "ip": info_data[0] if len(info_data) > 0 else ctx.ip,
            "name": info_data[1] if len(info_data) > 1 else "Unknown",
            "model": info_data[2] if len(info_data) > 2 else ctx.model,
            "version": info_data[3] if len(info_data) > 3 else "Unknown",
        }
        ctx.output(data, f"{data['model']} @ {data['ip']} (v{data['version']})")
    finally:
        ctx.disconnect()


# --------------------------------------------------------------------------
# Status command
# --------------------------------------------------------------------------
@cli.command()
@pass_context
def status(ctx):
    """Show mixer overview with channel names and levels."""
    ctx.connect()
    try:
        channels = []
        for i, strip in enumerate(ctx.mixer.strip):
            name = strip.config.name or f"Ch {i+1}"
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
        else:
            info_data = ctx.mixer.info_response
            model = info_data[2] if len(info_data) > 2 else ctx.model
            ip = info_data[0] if len(info_data) > 0 else ctx.ip
            click.echo(f"{model} @ {ip}")
            click.echo("-" * 40)
            for ch in channels:
                mute_str = " (muted)" if ch["muted"] else ""
                level_bar = _level_bar(ch["fader"])
                click.echo(
                    f"CH {ch['channel']:02d} [{ch['name'][:8]:8s}] {level_bar} {ch['fader']:+.1f} dB{mute_str}"
                )
    finally:
        ctx.disconnect()


def _level_bar(db: float, width: int = 10) -> str:
    """Generate ASCII level bar from dB value."""
    # Map -90..+10 to 0..width
    normalized = (db + 90) / 100
    filled = int(max(0, min(width, normalized * width)))
    return "\u2588" * filled + "\u2591" * (width - filled)


# --------------------------------------------------------------------------
# Channel command (ch)
# --------------------------------------------------------------------------
@cli.command("ch")
@click.argument("channel", type=int)
@click.argument("args", nargs=-1)
@pass_context
def channel_cmd(ctx, channel, args):
    """Control input channels (1-16).

    \b
    EXAMPLES:
        xair ch 1 fader -6        # Set fader to -6 dB
        xair ch 1 fader           # Get current fader value
        xair ch 1 mute on         # Mute channel
        xair ch 1 name "Kick"     # Set channel name
        xair ch 1 gain 40         # Set preamp gain
        xair ch 1 phantom on      # Enable phantom power
    """
    ctx.connect()
    try:
        _channel_control(ctx, "strip", channel, args)
    finally:
        ctx.disconnect()


@cli.command("bus")
@click.argument("bus_num", type=int)
@click.argument("args", nargs=-1)
@pass_context
def bus_cmd(ctx, bus_num, args):
    """Control output buses (1-6).

    \b
    EXAMPLES:
        xair bus 1 fader 0        # Set bus 1 to unity
        xair bus 1 mute off       # Unmute bus
        xair bus 1 name "Monitor" # Set bus name
    """
    ctx.connect()
    try:
        _channel_control(ctx, "bus", bus_num, args)
    finally:
        ctx.disconnect()


@cli.command("lr")
@click.argument("args", nargs=-1)
@pass_context
def lr_cmd(ctx, args):
    """Control main L/R output.

    \b
    EXAMPLES:
        xair lr fader -3          # Set main output to -3 dB
        xair lr mute on           # Mute main output
    """
    ctx.connect()
    try:
        _channel_control(ctx, "lr", None, args)
    finally:
        ctx.disconnect()


@cli.command("dca")
@click.argument("dca_num", type=int)
@click.argument("args", nargs=-1)
@pass_context
def dca_cmd(ctx, dca_num, args):
    """Control DCA groups (1-4).

    \b
    EXAMPLES:
        xair dca 1 mute off       # Unmute DCA 1
        xair dca 1 name "Drums"   # Name DCA group
        xair dca 1 fader 0        # Set DCA fader
    """
    ctx.connect()
    try:
        _channel_control(ctx, "dca", dca_num, args)
    finally:
        ctx.disconnect()


@cli.command("fx")
@click.argument("fx_num", type=int)
@click.argument("args", nargs=-1)
@pass_context
def fx_cmd(ctx, fx_num, args):
    """Control FX slots (1-4).

    \b
    EXAMPLES:
        xair fx 1 type 5          # Set FX type
    """
    ctx.connect()
    try:
        _channel_control(ctx, "fx", fx_num, args)
    finally:
        ctx.disconnect()


@cli.command("rtn")
@click.argument("rtn_num", type=int)
@click.argument("args", nargs=-1)
@pass_context
def rtn_cmd(ctx, rtn_num, args):
    """Control FX returns (1-4).

    \b
    EXAMPLES:
        xair rtn 1 fader -6       # Set FX return level
        xair rtn 1 mute off       # Unmute FX return
    """
    ctx.connect()
    try:
        _channel_control(ctx, "fxreturn", rtn_num, args)
    finally:
        ctx.disconnect()


def _channel_control(ctx, channel_type: str, num: Optional[int], args: tuple):
    """Generic channel control logic."""
    # Get the channel object
    if channel_type == "lr":
        obj = ctx.mixer.lr
    elif channel_type == "strip":
        if not 1 <= num <= len(ctx.mixer.strip):
            raise click.ClickException(
                f"Channel {num} out of range (1-{len(ctx.mixer.strip)})"
            )
        obj = ctx.mixer.strip[num - 1]
    elif channel_type == "bus":
        if not 1 <= num <= len(ctx.mixer.bus):
            raise click.ClickException(
                f"Bus {num} out of range (1-{len(ctx.mixer.bus)})"
            )
        obj = ctx.mixer.bus[num - 1]
    elif channel_type == "dca":
        if not 1 <= num <= len(ctx.mixer.dca):
            raise click.ClickException(
                f"DCA {num} out of range (1-{len(ctx.mixer.dca)})"
            )
        obj = ctx.mixer.dca[num - 1]
    elif channel_type == "fx":
        if not 1 <= num <= len(ctx.mixer.fx):
            raise click.ClickException(f"FX {num} out of range (1-{len(ctx.mixer.fx)})")
        obj = ctx.mixer.fx[num - 1]
    elif channel_type == "fxreturn":
        if not 1 <= num <= len(ctx.mixer.fxreturn):
            raise click.ClickException(
                f"FX Return {num} out of range (1-{len(ctx.mixer.fxreturn)})"
            )
        obj = ctx.mixer.fxreturn[num - 1]
    else:
        raise click.ClickException(f"Unknown channel type: {channel_type}")

    if not args:
        # Show all properties
        data = _get_channel_props(obj, channel_type)
        ctx.output(data)
        return

    # Parse property and optional value
    prop = args[0]
    value = args[1] if len(args) > 1 else None

    # Handle property access
    result = _access_property(obj, prop, value, channel_type, num, ctx)
    if result is not None:
        ctx.output(result)


def _get_channel_props(obj, channel_type: str) -> dict:
    """Get common properties for a channel."""
    props = {}

    # Config properties
    if hasattr(obj, "config"):
        props["name"] = obj.config.name
        props["color"] = obj.config.color

    # Mix properties
    if hasattr(obj, "mix"):
        props["fader"] = obj.mix.fader
        props["on"] = obj.mix.on

    # Mute (DCA style)
    if hasattr(obj, "on"):
        props["on"] = obj.on

    if hasattr(obj, "name"):
        props["name"] = obj.name

    if hasattr(obj, "fader"):
        props["fader"] = obj.fader

    return props


def _access_property(
    obj, prop: str, value: Optional[str], channel_type: str, num: Optional[int], ctx
) -> Optional[dict]:
    """Access a property on a channel object (get or set)."""
    # Property mappings
    prop_map = {
        # Simple mix properties
        "fader": ("mix", "fader", float),
        "mute": ("mix", "on", lambda v: v.lower() not in ("on", "true", "1"), True),
        "on": ("mix", "on", lambda v: v.lower() in ("on", "true", "1")),
        "lr": ("mix", "lr", lambda v: v.lower() in ("on", "true", "1")),
        "pan": ("mix", "pan", float),
        # Config properties
        "name": ("config", "name", str),
        "color": ("config", "color", int),
        # EQ
        "eq": ("eq", "on", lambda v: v.lower() in ("on", "true", "1")),
        # Gate
        "gate": ("gate", "on", lambda v: v.lower() in ("on", "true", "1")),
        # Dynamics (compressor)
        "comp": ("dyn", "on", lambda v: v.lower() in ("on", "true", "1")),
        # FX type
        "type": (None, "type", int),
    }

    # Handle gain and phantom via headamp
    if prop == "gain" and channel_type == "strip":
        headamp = ctx.mixer.headamp[num - 1]
        if value is None:
            return {"gain": headamp.gain, "unit": "dB"}
        headamp.gain = float(value)
        if not ctx.quiet:
            click.echo(f"gain = {value} dB")
        return None

    if prop == "phantom" and channel_type == "strip":
        headamp = ctx.mixer.headamp[num - 1]
        if value is None:
            return {"phantom": headamp.phantom}
        headamp.phantom = value.lower() in ("on", "true", "1")
        if not ctx.quiet:
            click.echo(f"phantom = {value}")
        return None

    # Handle send.<N>
    if prop.startswith("send."):
        send_num = int(prop.split(".")[1])
        if not hasattr(obj, "send"):
            raise click.ClickException(f"Channel type does not support sends")
        if not 1 <= send_num <= len(obj.send):
            raise click.ClickException(f"Send {send_num} out of range")
        send = obj.send[send_num - 1]
        if value is None:
            return {"send": send_num, "level": send.level, "unit": "dB"}
        send.level = float(value)
        if not ctx.quiet:
            click.echo(f"send.{send_num} = {value} dB")
        return None

    # Standard property access
    if prop not in prop_map:
        raise click.ClickException(f"Unknown property '{prop}'")

    subobj_name, attr_name, converter, *extra = prop_map[prop]
    invert = extra[0] if extra else False

    # Get the sub-object
    if subobj_name:
        if not hasattr(obj, subobj_name):
            raise click.ClickException(
                f"Property '{prop}' not available for this channel type"
            )
        subobj = getattr(obj, subobj_name)
    else:
        subobj = obj

    if value is None:
        # Get the value
        val = getattr(subobj, attr_name)
        if prop == "mute":
            val = not val  # Invert for mute display
        unit = "dB" if prop in ("fader", "pan") else None
        result = {prop: val}
        if unit:
            result["unit"] = unit
        return result
    else:
        # Set the value
        converted = converter(value)
        setattr(subobj, attr_name, converted)
        if not ctx.quiet:
            display_val = value
            click.echo(f"{prop} = {display_val}")
        return None


# --------------------------------------------------------------------------
# Scene commands
# --------------------------------------------------------------------------
@cli.group()
def scene():
    """Manage mixer scenes/snapshots."""
    pass


@scene.command("load")
@click.argument("scene_num", type=int)
@pass_context
def scene_load(ctx, scene_num):
    """Load a scene (1-64)."""
    if not 1 <= scene_num <= 64:
        raise click.ClickException("Scene number must be 1-64")

    ctx.connect()
    try:
        # Use raw OSC command for scene recall
        ctx.mixer.send("/-snap/load", scene_num - 1)
        if not ctx.quiet:
            click.echo(f"Loaded scene {scene_num}")
        if ctx.json_output:
            click.echo(json.dumps({"action": "load", "scene": scene_num}))
    finally:
        ctx.disconnect()


@scene.command("save")
@click.argument("scene_num", type=int)
@pass_context
def scene_save(ctx, scene_num):
    """Save to a scene slot (1-64)."""
    if not 1 <= scene_num <= 64:
        raise click.ClickException("Scene number must be 1-64")

    ctx.connect()
    try:
        # Use raw OSC command for scene save
        ctx.mixer.send("/-snap/save", scene_num - 1)
        if not ctx.quiet:
            click.echo(f"Saved to scene {scene_num}")
        if ctx.json_output:
            click.echo(json.dumps({"action": "save", "scene": scene_num}))
    finally:
        ctx.disconnect()


@scene.command("list")
@pass_context
def scene_list(ctx):
    """List scene names."""
    ctx.connect()
    try:
        scenes = []
        for i in range(64):
            name_response = ctx.mixer.query(f"/-snap/{i}/name")
            name = name_response[0] if name_response else f"Scene {i+1}"
            if name:  # Only show named scenes
                scenes.append({"slot": i + 1, "name": name})

        if ctx.json_output:
            click.echo(json.dumps({"scenes": scenes}))
        else:
            for s in scenes[:20]:  # Limit to first 20 for readability
                click.echo(f"{s['slot']:2d}: {s['name']}")
    finally:
        ctx.disconnect()


# --------------------------------------------------------------------------
# Raw OSC command
# --------------------------------------------------------------------------
@cli.command("raw")
@click.argument("path")
@click.argument("value", required=False)
@pass_context
def raw_cmd(ctx, path, value):
    """Send raw OSC command.

    \b
    EXAMPLES:
        xair raw /ch/01/mix/fader           # Query value
        xair raw /ch/01/mix/fader 0.75      # Set value (0-1 normalized)
    """
    ctx.connect()
    try:
        if value is None:
            # Query
            result = ctx.mixer.query(path)
            if ctx.json_output:
                click.echo(json.dumps({"path": path, "value": result}))
            else:
                click.echo(f"{path} = {result}")
        else:
            # Set - try to parse value as number
            try:
                if "." in value:
                    parsed_value = float(value)
                else:
                    parsed_value = int(value)
            except ValueError:
                parsed_value = value

            ctx.mixer.send(path, parsed_value)
            if not ctx.quiet:
                click.echo(f"Sent: {path} {parsed_value}")
    finally:
        ctx.disconnect()


# --------------------------------------------------------------------------
# Meters command
# --------------------------------------------------------------------------
@cli.command("meters")
@click.option("--watch", is_flag=True, help="Continuously update (Ctrl-C to stop)")
@pass_context
def meters_cmd(ctx, watch):
    """Show channel levels.

    Note: Meters require continuous polling and may not be accurate
    for brief snapshots.
    """
    ctx.connect()
    try:
        if watch:
            click.echo("Press Ctrl-C to stop")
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
    finally:
        ctx.disconnect()


def _show_meters(ctx):
    """Display current meter levels."""
    # Note: XAir meters require subscription via /meters
    # This is a simplified version showing fader positions
    for i, strip in enumerate(ctx.mixer.strip):
        name = strip.config.name or f"Ch {i+1}"
        fader = strip.mix.fader
        muted = not strip.mix.on
        mute_str = " M" if muted else "  "
        bar = _level_bar(fader, 20)
        click.echo(f"{i+1:2d} {name[:8]:8s} {bar} {fader:+6.1f}{mute_str}")


def main():
    """Entry point for CLI."""
    try:
        cli(standalone_mode=False)
    except click.ClickException as e:
        e.show()
        sys.exit(EXIT_USAGE if "usage" in str(e).lower() else EXIT_ERROR)
    except click.Abort:
        sys.exit(130)  # Standard for Ctrl-C


if __name__ == "__main__":
    main()
