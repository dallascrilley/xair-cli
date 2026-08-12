# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**xair** is a command-line interface (CLI) for controlling Behringer XAir and Midas MR digital mixers over OSC (Open Sound Control). The project is being refactored to improve the CLI with better UX, scriptability, and discoverability features.

### Key Facts

- **Language**: Python 3.10+
- **Build system**: Hatchling
- **Package manager**: pip/uv
- **Test framework**: pytest
- **Code style**: Ruff (formatter + linter)
- **License**: MIT

## Repository Structure

### Root Level

The Python package lives one level down, in `xair-cli/`. The repository root is
the workspace; the package directory is the distribution.

- `xair-cli/` - **Primary codebase**, and the `dc-xair-cli` package root
- `xair-cli/pyproject.toml` - Build config, entry point, ruff and pytest settings
- `xair-cli/src/xair/` - CLI implementation (Click-based)
- `xair-cli/lib/xair_api/` - Mixer API layer (vendored, see `NOTICE`)
- `xair-cli/tests/` - Test suite
- `setup.sh` - Creates/reuses a virtualenv and installs the package into it
  (`./setup.sh --dev` adds the dev extras)
- `docs/archive/` - Historical planning documents, not maintained

Three constraints that are easy to trip over:

- All development commands run from `xair-cli/`, not the repository root.
- `README.md`, `LICENSE`, and `NOTICE` exist at the root and again in
  `xair-cli/`, kept byte-identical. Hatchling only sees the inner copies and
  ships them in the wheel; GitHub renders the outer ones. Edit both.
- `xair-cli/lib/xair_api/` is a vendored and modified copy of the upstream
  `xair-api` package (MIT, Onyx and Iris). Keep the diff against upstream small
  and prefer sending fixes upstream. See `NOTICE`.

### Architecture

The CLI is split into two layers:

1. **CLI Layer** (`xair-cli/src/xair/`)
   - Command handlers using Click framework
   - User input parsing and validation
   - Output formatting (human-readable, JSON, plain key=value)
   - Commands: `channel`, `bus`, `lr`, `dca`, `fx`, `rtn`, `scene`, `batch`, `raw`, `config`, `completion`, `docs`, `info`, `status`, `discover`, `health`, `meters`

2. **API Layer** (`xair-cli/lib/xair_api/`)
   - OSC client wrapper for mixer communication
   - Adapter pattern: generic classes (`bus.py`, `lr.py`, etc.) with address-specific implementations
   - Mixer models: XR18, XR16, XR12, MR18, X32
   - Configuration and discovery via UDP broadcast

### Key Files

**CLI Entry Points:**

- `xair-cli/src/xair/main.py` - Main Click group with global options
- `xair-cli/src/xair/context.py` - Context object passed through commands
- `xair-cli/src/xair/commands/channel.py` - Channel/Bus/LR/DCA/FX/RTN handlers
- `xair-cli/src/xair/commands/scene.py` - Scene load/save/list
- `xair-cli/src/xair/commands/batch.py` - Batch command processor
- `xair-cli/src/xair/commands/system.py` - Info, status, discover, health, meters
- `xair-cli/src/xair/commands/docs_cmd.py` - Doc template create/update
- `xair-cli/src/xair/discover.py` - UDP broadcast mixer discovery

**API Layer:**

- `xair-cli/lib/xair_api/base.py` - `IRemoteObject`, shared getter/setter behavior
- `xair-cli/lib/xair_api/adapter.py` - Address-specific implementations
- `xair-cli/lib/xair_api/config.py` - Configuration file handling
- `xair-cli/lib/xair_api/kinds.py` - Per-model channel and bus counts

## Development Workflow

### Quick Start

```bash
# Install in development mode (from the package root)
cd xair-cli
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# The four checks CI runs, in order
ruff check .
ruff format . --check
mypy .
pytest

# Format code
ruff format .
```

### Running Single Tests

```bash
# Run a specific test file
pytest tests/test_cli_flags.py -v

# Run a specific test
pytest tests/test_cli_flags.py::test_json_output -v

# Run tests matching a pattern
pytest tests/ -k "channel" -v
```

### Testing Changes

- Tests are in `xair-cli/tests/` (uses pytest)
- `pythonpath` configured in `pyproject.toml` to include `src/` and `lib/`
- Mock mixer object created for testing (no real hardware needed)

### Build and Package

```bash
# Build wheel and sdist (from xair-cli/)
python -m build

# Install from wheel
pip install dist/dc_xair_cli-*.whl
```

Releases are automated. Release Please reads Conventional Commit messages to
bump the version in `xair-cli/pyproject.toml` and write
`xair-cli/CHANGELOG.md`, then `publish-pypi.yml` uploads to PyPI. Do not
hand-edit the version or the changelog.

## Important Patterns

### Context Object Pattern

The `Context` object flows through all commands via Click's `@pass_context` decorator. It maintains:

- Mixer connection and configuration
- Output format preferences (`json_output`, `plain_output`, `no_color`)
- Runtime flags (`verbose`, `dry_run`, `quiet`)
- Timeout settings

Example:

```python
@click.command()
@pass_context
def my_command(ctx: Context):
    ctx.output({"key": value})  # Respects output format
```

### Command Structure Pattern

Commands follow this structure:

1. Parse user input (channel ranges, property names, values)
2. Connect to mixer via `ctx.connect()`
3. Get/set property on mixer object
4. Format and output result

Multi-channel operations handle ranges (`1-4`), lists (`1,3,5`), and `all` keyword.

### Output Formatting

```python
# Three modes via Context.output():
--json      → JSON object
--plain     → key=value pairs (one per line)
(default)   → Human-readable with units/colors
```

### Relative Adjustments

Faders support relative adjustments via `+` or `--` prefix:

```
xair ch 1 fader +3   # Increase by 3 dB
xair ch 1 fader --6  # Decrease by 6 dB
```

## Feature History

The original 12-phase CLI improvement plan is complete. The plan documents were
removed once finished; `git log` and `xair-cli/CHANGELOG.md` are the record.

1. **Global Flags**: `--no-color`, `--verbose`, `--timeout`, `--dry-run`
2. **Output Modes**: JSON, plain, human-readable
3. **Discovery**: UDP broadcast-based `xair discover`
4. **Scene UX**: `--name` option, `scene show`, confirmation prompt
5. **Batch**: stdin/file-based command processor with `--continue-on-error`
6. **Completions**: Shell completion for bash, zsh, fish
7. **Config**: `config init` and `config show` commands
8. **Mute Toggle**: `mute toggle` support
9. **Relative Adjustments**: `+N` / `--N` syntax for faders
10. **Multi-Channel**: Range, list, and `all` keyword support
11. **Help Text**: Enhanced examples and property reference
12. **Exit Codes**: Specific codes for timeout and connection errors

## Code Quality

### Linting and Formatting

```bash
ruff check src/ lib/ tests/
ruff format src/ lib/ tests/
```

Configuration in `xair-cli/pyproject.toml`:

- Line length: 88 characters
- Target Python: 3.10+
- Quote style: double quotes (main), single quotes (legacy)

### Test Coverage

Current test files (all under `xair-cli/tests/`):

- `test_cli_flags.py` - Global flags and output modes
- `test_cli_output.py` - Output formatting
- `test_cli_channel.py` - Channel/bus/lr/dca/fx/rtn control
- `test_cli_discover.py` - Discovery command
- `test_cli_health.py` - Health check command
- `test_cli_docs.py` - Doc template commands
- `test_cli_batch.py` - Batch processor
- `test_cli_completion.py` - Shell completions
- `test_cli_scene.py` - Scene commands
- `test_cli_mute_toggle.py` - Mute toggle logic

### Type Hints

Code uses type hints throughout. Python 3.10+ allows cleaner syntax (e.g., `list[T]` instead of `List[T]`).

## OSC Communication

### Connection

- `xair_api.connect(ip, model, timeout)` returns mixer object
- Mixer model determines available channels and properties
- Connection uses OSC over UDP (port 10024 for discovery)

### Property Access

```python
mixer.ch[1].fader = -6.0  # Set channel 1 fader to -6 dB
value = mixer.ch[1].fader # Get current value
mixer.ch[1].mute = True   # Mute channel 1
```

### Address Format

OSC paths follow pattern: `/ch/01/mix/fader`, `/bus/01/mix/fader`, etc.
The adapter layer abstracts this via properties on channel/bus/etc objects.

## Configuration Files

### User Config

- Location: `~/.config/xair/config.toml`
- Format: TOML with `[connection]` section
- Options: `ip`, `model`
- Environment variables override config: `XAIR_IP`, `XAIR_MODEL`

### Environment Variables

- `XAIR_IP` - Mixer IP address
- `XAIR_MODEL` - Mixer model (XR18, XR16, XR12, MR18, X32)
- `XAIR_TIMEOUT` - Connection timeout in seconds
- `NO_COLOR` - Disable colored output (standard convention)

## Common Tasks

### Adding a New Command

1. Create handler function in `xair-cli/src/xair/commands/`
2. Import and register in `main.py` as Click command/group
3. Use `@pass_context` to access Context object
4. Call `ctx.connect()` to get mixer connection
5. Use `ctx.output()` for formatted response
6. Add tests to `xair-cli/tests/`

### Adding a New Mixer Model

1. Update `xair-cli/lib/xair_api/` if new channel/bus count
2. Update Click option choices in `main.py`
3. Update discovery logic if model uses different OSC paths
4. Add tests for model-specific behavior

### Debugging Commands

Use `--verbose` flag to see:

- Connection attempts and results
- OSC messages sent/received (if implemented)
- Configuration loaded
- Other debug info

Use `--dry-run` to preview commands without sending them. It builds the real
`xair_api` object graph over a recording transport (`src/xair/dryrun.py`), so
the previewed OSC addresses are the real ones and no mixer or network is
needed. Preview lines go to stderr; reads return placeholders.

## Known Limitations and Conventions

- `-6` sets an absolute value; `--6` is a relative decrease and `+6` a relative
  increase. Commands that take values pass unknown dash-leading tokens through
  (`ignore_unknown_options`), so negative literals are not read as options.
- Discovery timeout defaults to 3 seconds (raise it with `--timeout`)
- Discovery uses UDP broadcast, so it does not cross subnets
- Shell completions are static (not dynamic based on mixer state)
- `Context.success()` writes to stderr, so stdout stays clean for piping

## Debugging Tips

1. **Check environment**: `echo $XAIR_IP`, `echo $XAIR_MODEL`
2. **Try with explicit IP**: `xair --ip 192.168.1.50 info`
3. **Enable verbose output**: `xair --verbose info`
4. **Test discovery**: `xair discover --timeout 10`
5. **Check config file**: `xair config show`
6. **Use dry-run**: `xair --dry-run ch 1 mute on`
7. **Read test files** for expected behavior and mock patterns
