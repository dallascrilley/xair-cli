# Quick Start Guide

Get up and running with the xair CLI in minutes.

## Setup

From source (repo root):

```bash
./setup.sh
```

The PyPI package (`dc-xair-cli`) currently serves a stale build that predates
this guide; see the caveat in the [README's Installation
section](README.md#installation). Install from source until a release newer
than 2.4.3 is on PyPI.

Or manually:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e "./xair-cli"
```

## Find Your Mixer

```bash
xair discover
```

Output:

```
192.168.1.50     XR18   "My Mixer"
```

## Set Your Mixer IP

Option A - Environment variable:

```bash
export XAIR_IP="192.168.1.50"
```

Option B - Config file:

```bash
xair config init
# Edit ~/.config/xair/config.toml
```

Option C - Per-command flag:

```bash
xair --ip 192.168.1.50 info
```

## Basic Commands

### View Mixer Status

```bash
xair info                    # Mixer info
xair status                  # Channel overview
```

### Channel Control

```bash
# Single channel
xair ch 1 fader -6           # Set fader to -6 dB
xair ch 1 mute on            # Mute channel
xair ch 1 mute toggle        # Toggle mute

# Multiple channels
xair ch 1-4 mute on          # Mute channels 1-4
xair ch 1,3,5 fader 0        # Set specific channels
xair ch all mute off         # Unmute all

# Relative adjustments
xair ch 1 fader +3           # Increase by 3 dB
xair ch 1 fader --6          # Decrease by 6 dB
```

### Bus Control

```bash
xair bus 1 fader 0           # Set bus to unity
xair bus 1-4 mute off        # Unmute buses 1-4
```

### Main Output

```bash
xair lr fader -3             # Set main output
xair lr mute on              # Mute main
```

### Sends

```bash
xair ch 1 send.1 -10         # Channel 1 send to bus 1
xair ch 1 send.2 +3          # Relative adjustment
```

### Preamp (Channels Only)

```bash
xair ch 1 gain 35            # Set preamp gain
xair ch 1 phantom on         # Enable 48V phantom
```

## Scenes

```bash
xair scene list              # Show scene names
xair scene load 1            # Load scene 1
xair scene save 2            # Save to scene 2
xair scene save 3 --name "Soundcheck"
```

## Batch Operations

Create a command file `soundcheck.txt`:

```
# Mute all channels
ch all mute on

# Set drum channels
ch 1-4 fader -10
ch 1-4 mute off

# Set vocals
ch 5 fader -6
ch 5 mute off
```

Run it:

```bash
xair batch -f soundcheck.txt
```

Or pipe commands:

```bash
echo "ch 1 mute toggle" | xair batch
```

## Raw OSC Commands

```bash
xair raw /ch/01/mix/fader           # Query value
xair raw /ch/01/mix/fader 0.75      # Set value (0-1)
```

## Output Formats

```bash
xair ch 1 fader                     # Default: human readable
xair --json ch 1 fader              # JSON
xair --plain ch 1 fader             # key=value
```

## Dry Run

Preview commands without sending:

```bash
xair --dry-run ch 1-4 mute on
```

## Common Workflows

### Soundcheck Setup

```bash
xair ch all mute on
xair ch 1-4 fader -10
xair ch 1-4 mute off
xair bus 1 fader 0
```

### Quick Mute Groups

```bash
# Mute drums
xair ch 1-4 mute on

# Mute band, keep vocals
xair ch 1-8 mute on
xair ch 9 mute off
```

### Save Current State

```bash
xair scene save 10 --name "Pre-show"
```

### Reset Faders

```bash
xair ch all fader -90
xair bus all fader -90
xair lr fader 0
```
