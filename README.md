# xair-cli

Control Behringer X-Air and Midas MR mixers from the command line.

I wanted my mixer scriptable, so this talks OSC to the console directly instead
of driving the X AIR Edit GUI. Faders, mutes, sends, scenes, and soundcheck
routines all become shell commands you can commit to a repo.

```console
$ xair discover
192.168.1.50     XR18   "Main Room"

$ xair --ip 192.168.1.50 --json health
{"status": "ok", "ip": "192.168.1.50", "name": "Main Room", "model": "XR18", "version": "1.18", "connect": "ok", "info": "ok"}
```

## Features

- Faders, mutes, pans, EQ, dynamics, preamp gain, and sends
- Multi-channel targets: ranges (`1-4`), lists (`1,3,5`), or `all`
- Scene load, save, and list
- Mixer discovery over UDP broadcast
- Batch scripts from a file or stdin
- Three output modes: human-readable, JSON, and `key=value`
- Shell completion for bash, zsh, and fish

## Supported mixers

- Behringer XR18, XR16, XR12
- Midas MR18
- Behringer X32

## Installation

From PyPI (package name: `dc-xair-cli`, CLI: `xair`):

```bash
python -m venv .venv
source .venv/bin/activate
pip install dc-xair-cli
```

From source (repo root):

```bash
./setup.sh
```

Or manually:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e "./xair-cli"
```

## Quick start

```bash
# Discover mixers on the network
xair discover

# Show mixer info
xair --ip 192.168.1.50 info

# Control channels
xair --ip 192.168.1.50 ch 1 fader -6
xair --ip 192.168.1.50 ch 1-4 mute on

# Load a scene
xair --ip 192.168.1.50 scene load 1
```

See [QUICKSTART.md](https://github.com/dallascrilley/xair-cli/blob/main/QUICKSTART.md)
for more examples.

## Configuration

Create a config file to avoid passing `--ip` every time:

```bash
xair config init
```

Edit `~/.config/xair/config.toml`:

```toml
[connection]
ip = "192.168.1.50"
model = "XR18"
```

Or set environment variables:

```bash
export XAIR_IP="192.168.1.50"
export XAIR_MODEL="XR18"
```

## Commands

| Command      | Description                             |
| ------------ | --------------------------------------- |
| `info`       | Show mixer model, IP, and firmware       |
| `discover`   | Find mixers on the network               |
| `health`     | Run a read-only check of the connection  |
| `status`     | Show channel overview                    |
| `ch`         | Control input channels                   |
| `bus`        | Control output buses                     |
| `lr`         | Control main L/R output                  |
| `dca`        | Control DCA groups                       |
| `fx`         | Control FX slots                         |
| `rtn`        | Control FX returns                       |
| `scene`      | Manage scenes (load/save/list)           |
| `raw`        | Send raw OSC commands                    |
| `meters`     | Show channel levels                      |
| `batch`      | Execute commands from file               |
| `config`     | Manage configuration                     |
| `completion` | Generate shell completions               |
| `docs`       | Create or update documentation templates |

`xair health` exits non-zero when the mixer cannot be reached, so it works as a
readiness check in scripts:

```bash
xair --json health --details          # timings for connect and info
xair health --auto-discover           # find the mixer first, then check it
```

## Channel properties

| Property  | Description                 | Range         |
| --------- | --------------------------- | ------------- |
| `fader`   | Level in dB                 | -90 to +10    |
| `mute`    | Mute state                  | on/off/toggle |
| `name`    | Channel name                | string        |
| `gain`    | Preamp gain (channels only) | 0-60 dB       |
| `phantom` | 48V phantom power           | on/off        |
| `pan`     | Pan position                | -100 to +100  |
| `eq`      | EQ enable                   | on/off        |
| `gate`    | Gate enable                 | on/off        |
| `comp`    | Compressor enable           | on/off        |
| `send.N`  | Send level to bus N         | -90 to +10 dB |

## Relative adjustments

Use `+` or `--` for relative fader changes:

```bash
xair ch 1 fader +3      # Increase by 3 dB
xair ch 1 fader --6     # Decrease by 6 dB (double dash)
```

## Output formats

```bash
xair ch 1 fader              # Human readable
xair --json ch 1 fader       # JSON output
xair --plain ch 1 fader      # key=value pairs
```

## Shell completion

```bash
# Bash
xair completion bash >> ~/.bashrc

# Zsh
xair completion zsh >> ~/.zshrc

# Fish
xair completion fish > ~/.config/fish/completions/xair.fish
```

## Repository layout

The Python package lives one level down, in `xair-cli/`, so the repository root
holds the workspace and the package directory holds the distribution:

```
.                       repository root (docs, setup.sh, CI workflows)
└── xair-cli/           the dc-xair-cli package root
    ├── pyproject.toml  build config, entry point, pytest settings
    ├── src/xair/       CLI layer (Click commands, context, output)
    ├── lib/xair_api/   vendored OSC mixer API (see NOTICE)
    └── tests/          pytest suite
```

Two consequences worth knowing before you clone:

- Install and test commands run from `xair-cli/`, not the repository root.
  `./setup.sh` does that `cd` for you.
- `README.md`, `LICENSE`, and `NOTICE` exist at the root and again in
  `xair-cli/`, kept byte-identical. The build backend only sees the inner copies
  and puts them in the published package, while GitHub renders the outer ones.
  Edit both.

## Development

```bash
cd xair-cli
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

pytest                       # test suite
ruff check . && ruff format . --check
mypy .
```

CI runs the same four commands plus `python -m build` on every pull request.

## Non-goals

- No GUI. This is a command-line tool, and `xair raw` is the escape hatch for
  anything the typed commands do not cover.
- No mixer emulator. The test suite uses a mock mixer object, so it proves
  argument parsing, dispatch, and output formatting. It does not prove behavior
  against real hardware.
- Shell completions are static. They do not reflect the connected mixer's state.
- Discovery relies on UDP broadcast, so it will not cross subnets.

## Third-party code

`xair-cli/lib/xair_api/` is a vendored and modified copy of
[xair-api](https://github.com/onyx-and-iris/xair-api-python) by Onyx and Iris,
used under the MIT License. See
[NOTICE](https://github.com/dallascrilley/xair-cli/blob/main/NOTICE) for
attribution and the copyright lines it preserves.

## License

MIT. See [LICENSE](https://github.com/dallascrilley/xair-cli/blob/main/LICENSE).
