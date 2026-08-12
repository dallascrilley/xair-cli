"""Raw OSC command."""

import click

from xair.commands.channel import VALUE_ARGS
from xair.context import pass_context, requires_connection


@click.command("raw", context_settings=VALUE_ARGS)
# One variadic argument, not PATH + VALUE: ignore_unknown_options makes Click
# hand a misplaced flag over as PATH, and with fixed arity Click would then
# reject the *trailing* token before this callback ever runs. Collecting the
# tokens ourselves lets the error name the argument that is actually wrong.
@click.argument("args", nargs=-1, required=True, metavar="PATH [VALUE]")
@pass_context
@requires_connection
def raw_cmd(ctx, args):
    """Send raw OSC command.

    \b
    EXAMPLES:
        xair raw /ch/01/mix/fader           # Query value
        xair raw /ch/01/mix/fader 0.75      # Set value (0-1 normalized)
    """
    path = args[0]

    # VALUE_ARGS passes dash-leading tokens through as arguments so negative
    # values work (`raw /ch/01/mix/fader -1`). An OSC address always starts
    # with "/", so a dash-leading PATH is never a real path -- it is a
    # misplaced global flag or a typo, and must not be sent to the mixer.
    if path.startswith("-"):
        raise click.ClickException(
            f"Unexpected option-like argument: {path}. "
            "An OSC path starts with '/'. "
            f"Global flags go before the command: xair {path} raw /ch/01/mix/fader"
        )

    if len(args) > 2:
        extra = " ".join(args[2:])
        hint = (
            " Global flags go before the command."
            if any(a.startswith("-") for a in args[2:])
            else ""
        )
        raise click.ClickException(
            f"Unexpected extra arguments: {extra}. "
            f"raw takes one OSC path and at most one value.{hint}"
        )

    value = args[1] if len(args) > 1 else None

    if value is None:
        result = list(ctx.mixer.query(path))
        ctx.output({"path": path, "value": result}, f"{path} = {result}")
    else:
        try:
            if "." in value:
                parsed_value = float(value)
            else:
                parsed_value = int(value)
        except ValueError:
            parsed_value = value

        ctx.mixer.send(path, parsed_value)
        verb = "Would send" if ctx.dry_run else "Sent"
        ctx.changed(
            {"path": path, "value": parsed_value, "dry_run": ctx.dry_run},
            f"{verb}: {path} {parsed_value}",
        )
