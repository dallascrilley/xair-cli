"""Raw OSC command."""

import json

import click

from xair.commands.channel import VALUE_ARGS
from xair.context import pass_context, requires_connection


@click.command("raw", context_settings=VALUE_ARGS)
@click.argument("path")
@click.argument("value", required=False)
@pass_context
@requires_connection
def raw_cmd(ctx, path, value):
    """Send raw OSC command.

    \b
    EXAMPLES:
        xair raw /ch/01/mix/fader           # Query value
        xair raw /ch/01/mix/fader 0.75      # Set value (0-1 normalized)
    """
    if value is None:
        result = ctx.mixer.query(path)
        if ctx.json_output:
            click.echo(json.dumps({"path": path, "value": result}))
        else:
            click.echo(f"{path} = {result}")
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
