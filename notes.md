# Implementation Notes: xair CLI Improvements

## Phase 1: Global Flag Additions

### 1.1 `--no-color`

```python
@click.option("--no-color", is_flag=True, envvar="NO_COLOR", help="Disable colored output")
```

- Store in Context: `ctx.no_color`
- Check `TERM=dumb` as fallback
- Apply to `_level_bar()` and status output

### 1.2 `-v, --verbose`

```python
@click.option("-v", "--verbose", is_flag=True, help="Show debug information")
```

- Store in Context: `ctx.verbose`
- Log connection attempts, OSC messages sent/received
- Output to stderr (not stdout)

### 1.3 `--timeout`

```python
@click.option("--timeout", type=float, default=5.0, envvar="XAIR_TIMEOUT",
              help="Connection timeout in seconds")
```

- Pass to `xair_api.connect()` if supported
- Otherwise wrap connection in timeout context

### 1.4 `--dry-run`

```python
@click.option("--dry-run", is_flag=True, help="Preview commands without sending")
```

- Store in Context: `ctx.dry_run`
- In `Context.connect()`: skip actual connection
- In property setters: print OSC path/value instead of sending
- Create mock mixer object or intercept `mixer.send()`

---

## Phase 2: Output Modes

### Output Format Examples

```python
# JSON (--json)
{"fader": -6.0, "unit": "dB"}

# Plain (--plain)
fader=-6.0

# Human (default)
fader: -6.0 dB
```

### Updated Context.output()

```python
def output(self, data: dict, human_format: str = None):
    if self.json_output:
        click.echo(json.dumps(data))
    elif self.plain_output:
        for key, value in data.items():
            if key != "unit":  # Skip metadata
                click.echo(f"{key}={value}")
    elif human_format:
        click.echo(human_format)
    else:
        for key, value in data.items():
            click.echo(f"{key}: {value}")
```

---

## Phase 3: Discovery Command

### UDP Broadcast Implementation

```python
import socket

def discover_mixers(timeout: float = 3.0) -> list[dict]:
    """Discover XAir/MR mixers via UDP broadcast."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(timeout)

    # XAir uses OSC over UDP, port 10024
    # Send /xinfo query to broadcast address
    osc_message = b'/xinfo\x00\x00,\x00\x00\x00'  # OSC formatted
    sock.sendto(osc_message, ('<broadcast>', 10024))

    mixers = []
    start = time.time()
    while time.time() - start < timeout:
        try:
            data, addr = sock.recvfrom(1024)
            # Parse OSC response
            mixers.append(parse_xinfo_response(data, addr[0]))
        except socket.timeout:
            break

    return mixers
```

### Command

```python
@cli.command()
@click.option("--timeout", type=float, default=3.0, help="Discovery timeout")
def discover(timeout):
    """Find XAir/MR mixers on the network."""
    mixers = discover_mixers(timeout)
    if not mixers:
        click.echo("No mixers found", err=True)
        sys.exit(EXIT_NOT_FOUND)
    for m in mixers:
        click.echo(f"{m['ip']:15s}  {m['model']:5s}  \"{m['name']}\"")
```

---

## Phase 4: Scene UX Improvements

### 4.1 Scene Save with Name

```python
@scene.command("save")
@click.argument("scene_num", type=int)
@click.option("--name", help="Scene name")
@pass_context
def scene_save(ctx, scene_num, name):
    ctx.connect()
    try:
        if name:
            ctx.mixer.send(f"/-snap/{scene_num - 1}/name", name)
        ctx.mixer.send("/-snap/save", scene_num - 1)
        # ...
```

### 4.2 Scene Show

```python
@scene.command("show")
@click.argument("scene_num", type=int)
@pass_context
def scene_show(ctx, scene_num):
    ctx.connect()
    try:
        name = ctx.mixer.query(f"/-snap/{scene_num - 1}/name")
        data = {"slot": scene_num, "name": name[0] if name else ""}
        ctx.output(data)
```

### 4.3 Confirmation for Scene Load

```python
@scene.command("load")
@click.argument("scene_num", type=int)
@click.option("--force", "-f", is_flag=True, help="Skip confirmation")
@pass_context
def scene_load(ctx, scene_num, force):
    ctx.connect()
    try:
        name = ctx.mixer.query(f"/-snap/{scene_num - 1}/name")
        name_str = name[0] if name else f"Scene {scene_num}"

        if not force and sys.stdin.isatty():
            if not click.confirm(
                f"Load scene {scene_num} \"{name_str}\"? This overwrites current state"
            ):
                raise click.Abort()

        ctx.mixer.send("/-snap/load", scene_num - 1)
```

---

## Phase 5: Batch Command

### Implementation

```python
@cli.command()
@click.option("--file", "-f", type=click.File("r"), default="-",
              help="Command file (default: stdin)")
@click.option("--continue-on-error", is_flag=True,
              help="Continue after errors")
@pass_context
def batch(ctx, file, continue_on_error):
    """Execute commands from file or stdin.

    \b
    EXAMPLES:
        echo "ch 1 mute on" | xair batch
        xair batch -f soundcheck.txt
    """
    ctx.connect()
    try:
        for line_num, line in enumerate(file, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue

            try:
                # Parse and execute command
                args = shlex.split(line)
                _execute_batch_command(ctx, args)
            except Exception as e:
                click.echo(f"Line {line_num}: {e}", err=True)
                if not continue_on_error:
                    sys.exit(EXIT_ERROR)
    finally:
        ctx.disconnect()
```

---

## Phase 6: Shell Completions

### Using Click's Built-in Support

```python
@cli.command()
@click.argument("shell", type=click.Choice(["bash", "zsh", "fish"]))
def completion(shell):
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
```

---

## Phase 7: Config Commands

### Config Show

```python
@cli.group()
def config():
    """Manage configuration."""
    pass

@config.command("show")
@pass_context
def config_show(ctx):
    """Show active configuration."""
    for path in CONFIG_PATHS:
        if path.exists():
            click.echo(f"Config loaded from: {path}")
            with open(path) as f:
                click.echo(f.read())
            return
    click.echo("No config file found. Searched:")
    for path in CONFIG_PATHS:
        click.echo(f"  {path}")
```

### Config Init

```python
DEFAULT_CONFIG = """\
# xair CLI configuration

[connection]
# ip = "192.168.1.50"
# model = "XR18"

[defaults]
# timeout = 5.0
"""

@config.command("init")
@click.option("--path", type=click.Path(),
              default="~/.config/xair/config.toml")
def config_init(path):
    """Create default configuration file."""
    path = Path(path).expanduser()
    if path.exists():
        if not click.confirm(f"{path} exists. Overwrite?"):
            raise click.Abort()

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(DEFAULT_CONFIG)
    click.echo(f"Created {path}")
```

---

## Phase 8: Mute Toggle

### Property Handler Update

```python
# In _access_property(), update mute handling:
if prop == "mute" and value and value.lower() == "toggle":
    current = getattr(subobj, attr_name)
    new_value = not current
    setattr(subobj, attr_name, new_value)
    if not ctx.quiet:
        state = "on" if not new_value else "off"  # Inverted for mute
        click.echo(f"mute = {state}")
    return None
```

---

## Phase 9: Relative Fader Adjustments

### Detection and Application

```python
def _parse_fader_value(value: str, current: float) -> float:
    """Parse fader value, supporting relative adjustments."""
    value = value.strip()
    if value.startswith("+"):
        # Relative increase
        return current + float(value[1:])
    elif value.startswith("-") and value[1:].replace(".", "").isdigit():
        # Could be relative decrease OR absolute negative
        # Treat as absolute (negative dB is common)
        return float(value)
    else:
        return float(value)
```

Note: Need to read current value first for relative adjustments.

---

## Phase 10: Multi-Channel Operations

### Channel Spec Parser

```python
def parse_channel_spec(spec: str, max_channel: int) -> list[int]:
    """Parse channel specification.

    Examples:
        "1" -> [1]
        "1-4" -> [1, 2, 3, 4]
        "1,3,5" -> [1, 3, 5]
        "all" -> [1, 2, ..., max_channel]
    """
    if spec.lower() == "all":
        return list(range(1, max_channel + 1))

    channels = []
    for part in spec.split(","):
        if "-" in part:
            start, end = part.split("-", 1)
            channels.extend(range(int(start), int(end) + 1))
        else:
            channels.append(int(part))

    # Validate
    for ch in channels:
        if not 1 <= ch <= max_channel:
            raise ValueError(f"Channel {ch} out of range (1-{max_channel})")

    return sorted(set(channels))
```

### Updated Channel Command

```python
@cli.command("ch")
@click.argument("channel_spec")  # Changed from int to str
@click.argument("args", nargs=-1)
@pass_context
def channel_cmd(ctx, channel_spec, args):
    ctx.connect()
    try:
        channels = parse_channel_spec(channel_spec, len(ctx.mixer.strip))
        for ch in channels:
            _channel_control(ctx, "strip", ch, args)
    finally:
        ctx.disconnect()
```

---

## Phase 11: Improved Help Text

### Example for channel_cmd

```python
@cli.command("ch")
def channel_cmd(...):
    """Control input channels.

    \b
    CHANNEL can be:
        1       Single channel
        1-4     Range of channels
        1,3,5   List of channels
        all     All channels

    \b
    PROPERTIES:
        fader    Level in dB (-90 to +10), supports +N for relative
        mute     on|off|toggle
        name     Channel name (string)
        gain     Preamp gain in dB (0-60)
        phantom  on|off
        pan      -100 (L) to +100 (R)
        eq       on|off
        gate     on|off
        comp     on|off
        send.N   Send level to bus N

    \b
    EXAMPLES:
        xair ch 1 fader -6        # Set to -6 dB
        xair ch 1 fader +3        # Increase by 3 dB
        xair ch 1-4 mute on       # Mute channels 1-4
        xair ch all mute toggle   # Toggle mute on all
        xair ch 1 send.1 -10      # Set send to bus 1
    """
```

---

## Phase 12: Exit Code Refinement

### Updated Exit Codes

```python
EXIT_SUCCESS = 0
EXIT_ERROR = 1
EXIT_USAGE = 2
EXIT_CONNECTION = 3
EXIT_NOT_FOUND = 4
EXIT_TIMEOUT = 5  # NEW

# In Context.connect():
try:
    self.mixer = xair_api.connect(self.model, ip=self.ip, timeout=self.timeout)
except XAirRemoteConnectionTimeoutError as e:
    if self.verbose:
        click.echo(f"Timeout connecting to {e.ip}:{e.port}", err=True)
    sys.exit(EXIT_TIMEOUT)  # Specific exit code
```

---

## Dependencies

No new dependencies required. All features use:

- Click (existing)
- Standard library: socket, shlex, sys

## Testing Notes

Priority test cases:

1. `--dry-run` doesn't send OSC
2. Multi-channel parsing edge cases
3. Relative fader with negative current value
4. Batch command with errors
5. Discovery timeout behavior

---

## Temporary Typecheck Scope

- mypy excludes `xair-cli/lib/xair_api/` and a few CLI modules with known type gaps; scope will be tightened later.
