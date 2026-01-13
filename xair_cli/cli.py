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
import shlex
import socket
import sys
import time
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
EXIT_TIMEOUT = 5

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


def discover_mixers(timeout: float = 3.0) -> list[dict]:
    """Discover XAir/MR mixers on the network via UDP broadcast.

    Args:
        timeout: How long to wait for responses in seconds.

    Returns:
        List of discovered mixers with ip, model, and name.
    """
    mixers = []

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(min(timeout, 0.5))  # Short timeout for each recv

        # XAir uses OSC over UDP on port 10024
        # Send /xinfo query - OSC format: address + type tag
        osc_message = b"/xinfo\x00\x00,\x00\x00\x00"
        sock.sendto(osc_message, ("<broadcast>", 10024))

        start = time.time()
        while time.time() - start < timeout:
            try:
                data, addr = sock.recvfrom(1024)
                # Parse OSC response - /xinfo returns: IP, name, model, version
                mixer_info = _parse_xinfo_response(data, addr[0])
                if mixer_info and mixer_info not in mixers:
                    mixers.append(mixer_info)
            except socket.timeout:
                continue
            except OSError:
                break

        sock.close()
    except OSError:
        pass  # Network unavailable or permission denied

    return mixers


def _parse_xinfo_response(data: bytes, ip: str) -> dict | None:
    """Parse OSC /xinfo response.

    Returns dict with ip, model, name or None if parsing fails.
    """
    try:
        # OSC format: address string, type tag, then values
        # Find the null-terminated strings
        parts = data.split(b"\x00")
        # Filter empty parts and decode
        strings = [p.decode("utf-8", errors="ignore") for p in parts if p]

        if len(strings) >= 4:
            # Format: /xinfo, type_tag, server_ip, name, model, version
            return {
                "ip": ip,
                "name": strings[2] if len(strings) > 2 else "Unknown",
                "model": strings[3] if len(strings) > 3 else "Unknown",
            }
    except (IndexError, UnicodeDecodeError):
        pass

    return None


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
            # Skip connection in dry-run mode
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
@click.option("--config", type=click.Path(exists=True), help="Config file path")
@click.version_option(version="1.0.0", prog_name="xair")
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
    config,
):
    """Control Behringer XAir/Midas MR mixers from the command line."""
    # Load config file
    cfg = load_config(Path(config) if config else None)
    conn = cfg.get("connection", {})

    # Apply settings (flags > env > config)
    ctx.ip = ip or conn.get("ip")
    ctx.model = model or conn.get("model", "XR18")
    ctx.json_output = json_output
    ctx.plain_output = plain_output
    ctx.quiet = quiet
    ctx.no_color = no_color
    ctx.verbose = verbose
    ctx.timeout = timeout
    ctx.dry_run = dry_run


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
# Discover command
# --------------------------------------------------------------------------
@cli.command()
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
    mixers = discover_mixers(timeout=timeout)

    if not mixers:
        click.echo("No mixers found", err=True)
        sys.exit(EXIT_NOT_FOUND)

    if ctx.json_output:
        click.echo(json.dumps({"mixers": mixers}))
    elif ctx.plain_output:
        for m in mixers:
            click.echo(f"ip={m['ip']}")
            click.echo(f"model={m['model']}")
            click.echo(f"name={m['name']}")
    else:
        for m in mixers:
            click.echo(f"{m['ip']:15s}  {m['model']:5s}  \"{m['name']}\"")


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
@click.argument("channel_spec")
@click.argument("args", nargs=-1)
@pass_context
def channel_cmd(ctx, channel_spec, args):
    """Control input channels.

    \b
    CHANNEL can be:
        1       Single channel
        1-4     Range of channels
        1,3,5   List of channels
        all     All channels

    \b
    PROPERTIES:
        fader    Level in dB (-90 to +10), supports +N/--N for relative
        mute     on|off|toggle
        name     Channel name (string)
        gain     Preamp gain in dB (0-60)
        phantom  on|off (48V phantom power)
        pan      -100 (L) to +100 (R)
        eq       on|off (EQ enable)
        gate     on|off (gate enable)
        comp     on|off (compressor enable)
        send.N   Send level to bus N in dB

    \b
    EXAMPLES:
        xair ch 1 fader -6        # Set fader to -6 dB
        xair ch 1 fader           # Get current fader value
        xair ch 1-4 mute on       # Mute channels 1-4
        xair ch all mute toggle   # Toggle mute on all channels
        xair ch 1,3,5 fader +3    # Increase fader by 3 dB
        xair ch 1 send.1 -10      # Set send to bus 1
    """
    ctx.connect()
    try:
        channels = parse_channel_spec(channel_spec, len(ctx.mixer.strip))
        for ch in channels:
            _channel_control(ctx, "strip", ch, args)
    except ValueError as e:
        raise click.ClickException(str(e))
    finally:
        ctx.disconnect()


@cli.command("bus")
@click.argument("bus_spec")
@click.argument("args", nargs=-1)
@pass_context
def bus_cmd(ctx, bus_spec, args):
    """Control output buses.

    \b
    BUS can be:
        1       Single bus
        1-4     Range of buses
        1,3,5   List of buses
        all     All buses

    \b
    PROPERTIES:
        fader    Level in dB (-90 to +10), supports +N/--N for relative
        mute     on|off|toggle
        name     Bus name (string)
        pan      -100 (L) to +100 (R)
        eq       on|off (EQ enable)
        comp     on|off (compressor enable)

    \b
    EXAMPLES:
        xair bus 1 fader 0        # Set bus 1 to unity
        xair bus 1 mute off       # Unmute bus
        xair bus all mute on      # Mute all buses
        xair bus 1-4 fader --3    # Decrease all by 3 dB
    """
    ctx.connect()
    try:
        buses = parse_channel_spec(bus_spec, len(ctx.mixer.bus))
        for bus_num in buses:
            _channel_control(ctx, "bus", bus_num, args)
    except ValueError as e:
        raise click.ClickException(str(e))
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
@click.argument("dca_spec")
@click.argument("args", nargs=-1)
@pass_context
def dca_cmd(ctx, dca_spec, args):
    """Control DCA groups.

    \b
    DCA can be:
        1       Single DCA
        1-4     Range of DCAs
        all     All DCAs

    \b
    EXAMPLES:
        xair dca 1 mute off       # Unmute DCA 1
        xair dca all mute on      # Mute all DCAs
        xair dca 1 fader 0        # Set DCA fader
    """
    ctx.connect()
    try:
        dcas = parse_channel_spec(dca_spec, len(ctx.mixer.dca))
        for dca_num in dcas:
            _channel_control(ctx, "dca", dca_num, args)
    except ValueError as e:
        raise click.ClickException(str(e))
    finally:
        ctx.disconnect()


@cli.command("fx")
@click.argument("fx_spec")
@click.argument("args", nargs=-1)
@pass_context
def fx_cmd(ctx, fx_spec, args):
    """Control FX slots.

    \b
    EXAMPLES:
        xair fx 1 type 5          # Set FX type
        xair fx all               # Show all FX slots
    """
    ctx.connect()
    try:
        fxs = parse_channel_spec(fx_spec, len(ctx.mixer.fx))
        for fx_num in fxs:
            _channel_control(ctx, "fx", fx_num, args)
    except ValueError as e:
        raise click.ClickException(str(e))
    finally:
        ctx.disconnect()


@cli.command("rtn")
@click.argument("rtn_spec")
@click.argument("args", nargs=-1)
@pass_context
def rtn_cmd(ctx, rtn_spec, args):
    """Control FX returns.

    \b
    EXAMPLES:
        xair rtn 1 fader -6       # Set FX return level
        xair rtn all mute off     # Unmute all FX returns
    """
    ctx.connect()
    try:
        rtns = parse_channel_spec(rtn_spec, len(ctx.mixer.fxreturn))
        for rtn_num in rtns:
            _channel_control(ctx, "fxreturn", rtn_num, args)
    except ValueError as e:
        raise click.ClickException(str(e))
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


def _parse_bool_value(value: str, current: bool = None) -> bool:
    """Parse boolean value with toggle support.

    Args:
        value: String value ('on', 'off', 'true', 'false', '1', '0', 'toggle')
        current: Current value (required for toggle)

    Returns:
        Boolean result
    """
    v = value.lower()
    if v == "toggle":
        if current is None:
            raise ValueError("Cannot toggle without current value")
        return not current
    return v in ("on", "true", "1")


def parse_channel_spec(spec: str, max_channel: int) -> list[int]:
    """Parse channel specification.

    Supports:
        "1"     -> [1]
        "1-4"   -> [1, 2, 3, 4]
        "1,3,5" -> [1, 3, 5]
        "all"   -> [1, 2, ..., max_channel]

    Args:
        spec: Channel specification string
        max_channel: Maximum valid channel number

    Returns:
        Sorted list of unique channel numbers

    Raises:
        ValueError: If channel number is out of range or spec is invalid
    """
    if spec.lower() == "all":
        return list(range(1, max_channel + 1))

    channels = []
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            try:
                start, end = part.split("-", 1)
                channels.extend(range(int(start), int(end) + 1))
            except ValueError:
                raise ValueError(f"Invalid range: {part}")
        else:
            try:
                channels.append(int(part))
            except ValueError:
                raise ValueError(f"Invalid channel number: {part}")

    # Validate range
    for ch in channels:
        if not 1 <= ch <= max_channel:
            raise ValueError(f"Channel {ch} out of range (1-{max_channel})")

    return sorted(set(channels))


def _parse_fader_value(value: str, current: float = None) -> tuple[float, bool]:
    """Parse fader value with relative adjustment support.

    Args:
        value: String value (absolute like '-6' or relative like '+3' or '--3')
        current: Current value (required for relative adjustments)

    Returns:
        Tuple of (new_value, is_relative)
    """
    value = value.strip()

    # Check for relative adjustment: +N (increase) or --N (decrease, double dash)
    if value.startswith("+"):
        if current is None:
            raise ValueError("Cannot use relative adjustment without current value")
        delta = float(value[1:])
        return current + delta, True
    elif value.startswith("--"):
        # Double dash means relative decrease (since single - is negative dB)
        if current is None:
            raise ValueError("Cannot use relative adjustment without current value")
        delta = float(value[2:])
        return current - delta, True
    else:
        # Absolute value (including negative dB like -6)
        return float(value), False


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
            raise click.ClickException("Channel type does not support sends")
        if not 1 <= send_num <= len(obj.send):
            raise click.ClickException(f"Send {send_num} out of range")
        send = obj.send[send_num - 1]
        if value is None:
            return {"send": send_num, "level": send.level, "unit": "dB"}
        # Support relative adjustments for send levels
        current = send.level
        new_value, is_relative = _parse_fader_value(value, current)
        send.level = new_value
        if not ctx.quiet:
            if is_relative:
                click.echo(f"send.{send_num} = {new_value:.1f} dB ({value})")
            else:
                click.echo(f"send.{send_num} = {new_value:.1f} dB")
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
        # Set the value - handle fader with relative adjustment support
        if prop == "fader":
            current = getattr(subobj, attr_name)
            new_value, is_relative = _parse_fader_value(value, current)
            setattr(subobj, attr_name, new_value)
            if not ctx.quiet:
                if is_relative:
                    click.echo(f"{prop} = {new_value:.1f} dB ({value})")
                else:
                    click.echo(f"{prop} = {new_value:.1f} dB")
        else:
            converted = converter(value)
            setattr(subobj, attr_name, converted)
            if not ctx.quiet:
                click.echo(f"{prop} = {value}")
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
@click.option("-f", "--force", is_flag=True, help="Skip confirmation prompt")
@pass_context
def scene_load(ctx, scene_num, force):
    """Load a scene (1-64).

    By default, prompts for confirmation when running interactively.
    Use --force to skip the confirmation.
    """
    if not 1 <= scene_num <= 64:
        raise click.ClickException("Scene number must be 1-64")

    # Prompt for confirmation in interactive mode unless --force
    if not force and sys.stdin.isatty() and not ctx.quiet:
        if not click.confirm(
            f"Load scene {scene_num}? This will overwrite current mixer state"
        ):
            raise click.Abort()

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
@click.option("--name", help="Scene name to save")
@pass_context
def scene_save(ctx, scene_num, name):
    """Save to a scene slot (1-64).

    Optionally set the scene name with --name.
    """
    if not 1 <= scene_num <= 64:
        raise click.ClickException("Scene number must be 1-64")

    ctx.connect()
    try:
        # Set scene name if provided
        if name:
            ctx.mixer.send(f"/-snap/{scene_num - 1}/name", name)

        # Use raw OSC command for scene save
        ctx.mixer.send("/-snap/save", scene_num - 1)
        if not ctx.quiet:
            if name:
                click.echo(f'Saved to scene {scene_num} "{name}"')
            else:
                click.echo(f"Saved to scene {scene_num}")
        if ctx.json_output:
            data = {"action": "save", "scene": scene_num}
            if name:
                data["name"] = name
            click.echo(json.dumps(data))
    finally:
        ctx.disconnect()


@scene.command("show")
@click.argument("scene_num", type=int)
@pass_context
def scene_show(ctx, scene_num):
    """Show details for a scene (1-64)."""
    if not 1 <= scene_num <= 64:
        raise click.ClickException("Scene number must be 1-64")

    ctx.connect()
    try:
        name_response = ctx.mixer.query(f"/-snap/{scene_num - 1}/name")
        name = name_response[0] if name_response else ""

        data = {"slot": scene_num, "name": name}
        ctx.output(data, f'Scene {scene_num}: "{name}"')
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


# --------------------------------------------------------------------------
# Batch command
# --------------------------------------------------------------------------
@cli.command("batch")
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
    ctx.connect()
    try:
        for line_num, line in enumerate(input_file, 1):
            line = line.strip()

            # Skip empty lines and comments
            if not line or line.startswith("#"):
                continue

            try:
                # Parse the command line
                args = shlex.split(line)
                if not args:
                    continue

                # Execute the command
                _execute_batch_line(ctx, args, line_num)

            except Exception as e:
                click.echo(f"Line {line_num}: {e}", err=True)
                if not continue_on_error:
                    sys.exit(EXIT_ERROR)
    finally:
        ctx.disconnect()


def _execute_batch_line(ctx, args: list, line_num: int):
    """Execute a single batch command line.

    Supports: ch, bus, lr, dca, fx, rtn, raw commands.
    Supports multi-channel specs (1-4, 1,3,5, all).
    """
    if not args:
        return

    cmd = args[0]
    cmd_args = args[1:]

    if cmd == "ch" and len(cmd_args) >= 1:
        channels = parse_channel_spec(cmd_args[0], len(ctx.mixer.strip))
        for channel in channels:
            _channel_control(ctx, "strip", channel, tuple(cmd_args[1:]))
    elif cmd == "bus" and len(cmd_args) >= 1:
        buses = parse_channel_spec(cmd_args[0], len(ctx.mixer.bus))
        for bus_num in buses:
            _channel_control(ctx, "bus", bus_num, tuple(cmd_args[1:]))
    elif cmd == "lr":
        _channel_control(ctx, "lr", None, tuple(cmd_args))
    elif cmd == "dca" and len(cmd_args) >= 1:
        dcas = parse_channel_spec(cmd_args[0], len(ctx.mixer.dca))
        for dca_num in dcas:
            _channel_control(ctx, "dca", dca_num, tuple(cmd_args[1:]))
    elif cmd == "fx" and len(cmd_args) >= 1:
        fxs = parse_channel_spec(cmd_args[0], len(ctx.mixer.fx))
        for fx_num in fxs:
            _channel_control(ctx, "fx", fx_num, tuple(cmd_args[1:]))
    elif cmd == "rtn" and len(cmd_args) >= 1:
        rtns = parse_channel_spec(cmd_args[0], len(ctx.mixer.fxreturn))
        for rtn_num in rtns:
            _channel_control(ctx, "fxreturn", rtn_num, tuple(cmd_args[1:]))
    elif cmd == "raw" and len(cmd_args) >= 1:
        path = cmd_args[0]
        value = cmd_args[1] if len(cmd_args) > 1 else None
        if value:
            try:
                if "." in value:
                    value = float(value)
                else:
                    value = int(value)
            except ValueError:
                pass
            ctx.mixer.send(path, value)
        else:
            result = ctx.mixer.query(path)
            click.echo(f"{path} = {result}")
    else:
        raise click.ClickException(f"Unknown command: {cmd}")


# --------------------------------------------------------------------------
# Completion command
# --------------------------------------------------------------------------
@cli.command("completion")
@click.argument("shell", type=click.Choice(["bash", "zsh", "fish"]))
def completion_cmd(shell):
    """Generate shell completion script.

    \b
    EXAMPLES:
        xair completion bash >> ~/.bashrc
        xair completion zsh >> ~/.zshrc
        xair completion fish > ~/.config/fish/completions/xair.fish
    """
    from click.shell_completion import get_completion_class

    comp_cls = get_completion_class(shell)
    comp = comp_cls(cli, {}, "xair", "_XAIR_COMPLETE")
    click.echo(comp.source())


# --------------------------------------------------------------------------
# Config commands
# --------------------------------------------------------------------------
DEFAULT_CONFIG = """\
# xair CLI configuration

[connection]
# ip = "192.168.1.50"
# model = "XR18"

[defaults]
# timeout = 5.0
"""


@cli.group()
def config():
    """Manage configuration."""
    pass


@config.command("show")
@pass_context
def config_show(ctx):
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
