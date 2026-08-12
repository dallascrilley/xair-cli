"""Channel control commands (ch, bus, lr, dca, fx, rtn)."""

from dataclasses import dataclass
from typing import Optional, Callable, Any

import click

from xair.constants import ChannelType
from xair.context import pass_context, requires_connection
from xair.utils import (
    is_value_token,
    parse_bool_value,
    parse_channel_spec,
    parse_fader_value,
)

# Mixer values are routinely negative (`fader -6`, `pan -50`, `send.1 -10`).
# Click would otherwise read a leading dash as an option and fail with
# "No such option: -6", so every command that takes free-form values passes
# unknown dash-leading tokens through as arguments instead.
VALUE_ARGS: dict[str, bool] = {"ignore_unknown_options": True}

# Properties documented as "on|off|toggle". They resolve through
# parse_bool_value so `toggle` actually toggles and a bad value errors
# instead of being read as "off".
BOOL_PROPS = frozenset({"mute", "on", "lr", "eq", "gate", "comp"})


@dataclass(frozen=True)
class PropSpec:
    subobj: Optional[str]
    attr: str
    convert: Callable[[str], Any]
    #: True when a channel type may expose this property directly on the
    #: object instead of under `subobj` (DCA groups carry on/name/color that
    #: way). Only set it where `attr` uniquely identifies the property: `eq`,
    #: `gate` and `comp` all use attr="on", so allowing them to fall back
    #: would route them to a DCA's mute state.
    allow_direct: bool = False


@dataclass(frozen=True)
class ChannelConfig:
    """Configuration for a channel type in the dispatch table."""

    mixer_attr: str  # Attribute name on mixer (e.g., "strip", "bus")
    display_name: str  # Human-readable name for error messages
    requires_num: bool = True  # Whether channel number is required (False for LR)


# Dispatch table: maps ChannelType enum -> ChannelConfig
CHANNEL_CONFIGS: dict[ChannelType, ChannelConfig] = {
    ChannelType.STRIP: ChannelConfig(mixer_attr="strip", display_name="Channel"),
    ChannelType.BUS: ChannelConfig(mixer_attr="bus", display_name="Bus"),
    ChannelType.LR: ChannelConfig(
        mixer_attr="lr", display_name="Main L/R", requires_num=False
    ),
    ChannelType.DCA: ChannelConfig(mixer_attr="dca", display_name="DCA"),
    ChannelType.FX: ChannelConfig(mixer_attr="fx", display_name="FX"),
    ChannelType.FXRETURN: ChannelConfig(
        mixer_attr="fxreturn", display_name="FX Return"
    ),
}


def _resolve_channel_object(ctx, channel_type: ChannelType, num: Optional[int]):
    """Resolve channel type and number to mixer object using dispatch table.

    Returns the mixer object for the given channel type and number.
    Raises ClickException for invalid types or out-of-range numbers.
    """
    if channel_type not in CHANNEL_CONFIGS:
        raise click.ClickException(f"Unknown channel type: {channel_type}")

    config = CHANNEL_CONFIGS[channel_type]

    # Not every model exposes every section: an X32 has no `lr`, so this
    # would otherwise be a raw AttributeError traceback.
    target = getattr(ctx.mixer, config.mixer_attr, None)
    if target is None:
        raise click.ClickException(
            f"{config.display_name} is not available on the {ctx.model}. "
            "Use `xair raw` to address it directly."
        )

    # Handle LR (no number required)
    if not config.requires_num:
        return target

    # Number is required for all other types
    if num is None:
        raise click.ClickException(f"{config.display_name} number is required")

    # Get the collection and validate range
    collection = target
    if not 1 <= num <= len(collection):
        raise click.ClickException(
            f"{config.display_name} {num} out of range (1-{len(collection)})"
        )

    return collection[num - 1]


@click.command("ch", context_settings=VALUE_ARGS)
@click.argument("channel_spec")
@click.argument("args", nargs=-1)
@pass_context
@requires_connection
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
    try:
        channels = parse_channel_spec(channel_spec, len(ctx.mixer.strip), "Channel")
        for ch in channels:
            _channel_control(ctx, ChannelType.STRIP, ch, args)
    except ValueError as e:
        raise click.ClickException(str(e))


@click.command("bus", context_settings=VALUE_ARGS)
@click.argument("bus_spec")
@click.argument("args", nargs=-1)
@pass_context
@requires_connection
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
    try:
        buses = parse_channel_spec(bus_spec, len(ctx.mixer.bus), "Bus")
        for bus_num in buses:
            _channel_control(ctx, ChannelType.BUS, bus_num, args)
    except ValueError as e:
        raise click.ClickException(str(e))


@click.command("lr", context_settings=VALUE_ARGS)
@click.argument("args", nargs=-1)
@pass_context
@requires_connection
def lr_cmd(ctx, args):
    """Control main L/R output.

    \b
    EXAMPLES:
        xair lr fader -3          # Set main output to -3 dB
        xair lr mute on           # Mute main output
    """
    # lr takes no channel spec, so it has no parse_channel_spec call to wrap --
    # but the value parsers below it still raise ValueError, and without this
    # `lr fader abc` reached the user as a traceback instead of an error.
    try:
        _channel_control(ctx, ChannelType.LR, None, args)
    except ValueError as e:
        raise click.ClickException(str(e))


@click.command("dca", context_settings=VALUE_ARGS)
@click.argument("dca_spec")
@click.argument("args", nargs=-1)
@pass_context
@requires_connection
def dca_cmd(ctx, dca_spec, args):
    """Control DCA groups.

    \b
    DCA can be:
        1       Single DCA
        1-4     Range of DCAs
        all     All DCAs

    \b
    PROPERTIES:
        mute     on|off|toggle
        name     DCA name (string)
        color    DCA colour index

    \b
    EXAMPLES:
        xair dca 1 mute off       # Unmute DCA 1
        xair dca all mute on      # Mute all DCAs
        xair dca 1 name "Drums"   # Rename DCA 1

    DCA level is not exposed; use `xair raw` for it.
    """
    try:
        dcas = parse_channel_spec(dca_spec, len(ctx.mixer.dca), "DCA")
        for dca_num in dcas:
            _channel_control(ctx, ChannelType.DCA, dca_num, args)
    except ValueError as e:
        raise click.ClickException(str(e))


@click.command("fx", context_settings=VALUE_ARGS)
@click.argument("fx_spec")
@click.argument("args", nargs=-1)
@pass_context
@requires_connection
def fx_cmd(ctx, fx_spec, args):
    """Control FX slots.

    \b
    EXAMPLES:
        xair fx 1 type 5          # Set FX type
        xair fx all               # Show all FX slots
    """
    try:
        fxs = parse_channel_spec(fx_spec, len(ctx.mixer.fx), "FX")
        for fx_num in fxs:
            _channel_control(ctx, ChannelType.FX, fx_num, args)
    except ValueError as e:
        raise click.ClickException(str(e))


@click.command("rtn", context_settings=VALUE_ARGS)
@click.argument("rtn_spec")
@click.argument("args", nargs=-1)
@pass_context
@requires_connection
def rtn_cmd(ctx, rtn_spec, args):
    """Control FX returns.

    \b
    EXAMPLES:
        xair rtn 1 fader -6       # Set FX return level
        xair rtn all mute off     # Unmute all FX returns
    """
    try:
        rtns = parse_channel_spec(rtn_spec, len(ctx.mixer.fxreturn), "FX Return")
        for rtn_num in rtns:
            _channel_control(ctx, ChannelType.FXRETURN, rtn_num, args)
    except ValueError as e:
        raise click.ClickException(str(e))


def _channel_control(
    ctx, channel_type: ChannelType, num: Optional[int], args: tuple
) -> None:
    """Generic channel control logic."""
    obj = _resolve_channel_object(ctx, channel_type, num)

    if not args:
        data = _get_channel_props(obj, channel_type)
        ctx.output(data)
        return

    # These commands accept dash-leading values (see VALUE_ARGS), so a
    # misplaced global flag arrives as an ordinary argument in *any* position,
    # not just the surplus one. Checking arity alone let `ch 1 name --json`
    # through as a value: it renamed the channel to "--json" and exited 0,
    # silently, for every channel in the spec. Scan every position, and blame
    # the first token that is a flag rather than a value -- with a fixed
    # position, `ch 1 --json fader -6` blamed the legitimate `-6`.
    flag = next((a for a in args if a.startswith("-") and not is_value_token(a)), None)
    if flag is not None:
        # Name the flag the user actually typed and the subcommand they
        # actually ran; a hardcoded example is wrong for every other case.
        click_ctx = click.get_current_context(silent=True)
        command = click_ctx.info_name if click_ctx is not None else "ch"
        raise click.ClickException(
            f"Unexpected option-like argument: {flag}. "
            f"Global flags go before the command: xair {flag} {command} ..."
        )

    # Reject surplus positional arguments rather than silently ignoring them.
    if len(args) > 2:
        extra = " ".join(args[2:])
        raise click.ClickException(f"Unexpected extra arguments: {extra}.")

    prop = args[0]
    value = args[1] if len(args) > 1 else None

    result = _access_property(obj, prop, value, channel_type, num, ctx)
    if result is not None:
        ctx.output(result)


def _get_channel_props(obj, channel_type: str) -> dict[str, object]:
    """Get common properties for a channel."""
    props: dict[str, object] = {}

    # Probe the class, never the instance: on a DCA these are properties that
    # issue an OSC query, so `hasattr(obj, "on")` would read the mixer once
    # just to decide whether to read it again.
    cls = type(obj)

    if hasattr(cls, "config"):
        props["name"] = obj.config.name
        props["color"] = obj.config.color

    if hasattr(cls, "mix"):
        props["fader"] = obj.mix.fader
        props["on"] = obj.mix.on

    if hasattr(cls, "on"):
        props["on"] = obj.on

    if hasattr(cls, "name"):
        props["name"] = obj.name

    if hasattr(cls, "fader"):
        props["fader"] = obj.fader

    if hasattr(cls, "color"):
        props["color"] = obj.color

    if hasattr(cls, "type"):
        props["type"] = obj.type

    return props


def _access_property(
    obj,
    prop: str,
    value: Optional[str],
    channel_type: ChannelType,
    num: Optional[int],
    ctx,
) -> Optional[dict[str, object]]:
    """Access a property on a channel object (get or set)."""
    prop_map: dict[str, PropSpec] = {
        "fader": PropSpec("mix", "fader", float),
        "mute": PropSpec(
            "mix",
            "on",
            lambda v: v.lower() not in ("on", "true", "1"),
            allow_direct=True,
        ),
        "on": PropSpec(
            "mix", "on", lambda v: v.lower() in ("on", "true", "1"), allow_direct=True
        ),
        "lr": PropSpec("mix", "lr", lambda v: v.lower() in ("on", "true", "1")),
        "pan": PropSpec("mix", "pan", float),
        "name": PropSpec("config", "name", str, allow_direct=True),
        "color": PropSpec("config", "color", int, allow_direct=True),
        "eq": PropSpec("eq", "on", lambda v: v.lower() in ("on", "true", "1")),
        "gate": PropSpec("gate", "on", lambda v: v.lower() in ("on", "true", "1")),
        "comp": PropSpec("dyn", "on", lambda v: v.lower() in ("on", "true", "1")),
        "type": PropSpec(None, "type", int),
    }

    # Handle gain and phantom via headamp
    if prop == "gain" and channel_type == ChannelType.STRIP:
        if num is None:
            raise click.ClickException("Channel number is required for gain")
        headamp = ctx.mixer.headamp[num - 1]
        if value is None:
            return {"gain": headamp.gain, "unit": "dB"}
        headamp.gain = float(value)
        ctx.changed({"gain": float(value), "unit": "dB"}, f"gain = {value} dB")
        return None

    if prop == "phantom" and channel_type == ChannelType.STRIP:
        if num is None:
            raise click.ClickException("Channel number is required for phantom")
        headamp = ctx.mixer.headamp[num - 1]
        if value is None:
            return {"phantom": headamp.phantom}
        try:
            enabled = parse_bool_value(value)
        except ValueError as e:
            raise click.ClickException(str(e))
        headamp.phantom = enabled
        state = "on" if enabled else "off"
        ctx.changed({"phantom": state}, f"phantom = {state}")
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
        current = send.level
        new_value, is_relative = parse_fader_value(value, current)
        send.level = new_value
        suffix = f" ({value})" if is_relative else ""
        ctx.changed(
            {"send": send_num, "level": round(new_value, 1), "unit": "dB"},
            f"send.{send_num} = {new_value:.1f} dB{suffix}",
        )
        return None

    if prop not in prop_map:
        raise click.ClickException(f"Unknown property '{prop}'")

    spec = prop_map[prop]

    if spec.subobj is None:
        # Property lives on the object itself (e.g. FX type). Confirm the
        # class actually declares it: without this, `ch 1 type 5` would set a
        # plain Python attribute and report success while sending nothing.
        if not hasattr(type(obj), spec.attr):
            raise click.ClickException(
                f"Property '{prop}' not available for this channel type"
            )
        subobj = obj
    elif hasattr(obj, spec.subobj):
        subobj = getattr(obj, spec.subobj)
    elif spec.allow_direct and hasattr(type(obj), spec.attr):
        # DCA groups carry on/name/color directly instead of under .mix.
        # Ask the class, not the instance: these are properties that issue an
        # OSC query when read, and probing for existence must not send one.
        subobj = obj
    else:
        raise click.ClickException(
            f"Property '{prop}' not available for this channel type"
        )

    if value is None:
        val = getattr(subobj, spec.attr)
        if prop == "mute":
            val = not val
        # pan is a -100..+100 position, not a level: it has no dB unit.
        unit = "dB" if prop == "fader" else None
        result = {prop: val}
        if unit:
            result["unit"] = unit
        return result
    else:
        if prop == "fader":
            current = getattr(subobj, spec.attr)
            new_value, is_relative = parse_fader_value(value, current)
            setattr(subobj, spec.attr, new_value)
            suffix = f" ({value})" if is_relative else ""
            ctx.changed(
                {prop: round(new_value, 1), "unit": "dB"},
                f"{prop} = {new_value:.1f} dB{suffix}",
            )
        elif prop in BOOL_PROPS:
            state = _set_bool_property(subobj, spec, prop, value)
            ctx.changed({prop: state}, f"{prop} = {state}")
        else:
            converted = spec.convert(value)
            setattr(subobj, spec.attr, converted)
            ctx.changed({prop: value}, f"{prop} = {value}")
        return None


def _set_bool_property(subobj, spec: PropSpec, prop: str, value: str) -> str:
    """Set an on/off/toggle property and return the resulting state.

    `mute` is stored inverted (the mixer attribute is `on`), so the toggle and
    the reported state are both computed in mute-space and flipped on the way
    to the mixer.
    """
    inverted = prop == "mute"
    value = value.strip()
    try:
        if value.lower() == "toggle":
            # Only read when we have to: every read is an OSC round trip.
            stored = getattr(subobj, spec.attr)
            current = (not stored) if inverted else stored
            desired = parse_bool_value("toggle", current=bool(current))
        else:
            desired = parse_bool_value(value)
    except ValueError as e:
        raise click.ClickException(str(e))

    setattr(subobj, spec.attr, (not desired) if inverted else desired)
    return "on" if desired else "off"
