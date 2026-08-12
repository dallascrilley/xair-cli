#!/usr/bin/env bash
# Setup script for xair CLI.
#
# Installs the package from source into a virtualenv, because neither
# `uv pip install` nor a sane `pip install` should be pointed at a system
# Python. Resolution order for the target environment:
#
#   1. an already-activated virtualenv ($VIRTUAL_ENV)
#   2. ./.venv at the repository root, created if missing
#
# Usage: ./setup.sh [--dev]
#   --dev  also install the test/lint/build extras

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")" && pwd)"
PKG_DIR="$REPO_ROOT/xair-cli"
EXTRAS=""

for arg in "$@"; do
    case "$arg" in
        --dev) EXTRAS="[dev]" ;;
        -h|--help)
            sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
            exit 0
            ;;
        *)
            echo "Unknown option: $arg (try --dev or --help)" >&2
            exit 2
            ;;
    esac
done

# Absolute path to a venv's python, tolerating POSIX and Windows layouts.
venv_python() {
    if [ -x "$1/bin/python" ]; then
        echo "$1/bin/python"
    elif [ -x "$1/Scripts/python.exe" ]; then
        echo "$1/Scripts/python.exe"
    fi
}

# The package requires Python 3.10+; say so before pip's resolver does.
require_python_310() {
    if ! "$1" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
        echo "Error: xair needs Python 3.10 or newer." >&2
        echo "  found: $1 ($("$1" --version 2>&1 || echo 'unknown'))" >&2
        if [ -n "${VIRTUAL_ENV:-}" ]; then
            echo "  fix:   deactivate this virtualenv, then re-run ./setup.sh" >&2
        else
            echo "  fix:   PYTHON=/path/to/python3.12 ./setup.sh" >&2
            echo "         (delete $VENV first if it already exists)" >&2
        fi
        exit 1
    fi
}

if [ -n "${VIRTUAL_ENV:-}" ]; then
    VENV="$VIRTUAL_ENV"
    echo "Using the activated virtualenv: $VENV"
else
    VENV="$REPO_ROOT/.venv"
    if [ -n "$(venv_python "$VENV")" ]; then
        echo "Reusing existing virtualenv: $VENV"
    elif command -v uv >/dev/null 2>&1; then
        echo "Creating virtualenv with uv: $VENV"
        if [ -n "${PYTHON:-}" ]; then
            uv venv --python "$PYTHON" "$VENV"
        else
            uv venv "$VENV"
        fi
    else
        echo "Creating virtualenv with python -m venv: $VENV"
        require_python_310 "${PYTHON:-python3}"
        "${PYTHON:-python3}" -m venv "$VENV"
    fi
fi

PYTHON_BIN="$(venv_python "$VENV")"
if [ -z "$PYTHON_BIN" ]; then
    echo "Error: no python interpreter found in $VENV" >&2
    exit 1
fi

# Check the interpreter that will actually run xair, whichever branch above
# produced it — including a reused ./.venv or an activated $VIRTUAL_ENV.
require_python_310 "$PYTHON_BIN"

echo "Installing xair CLI (editable) from $PKG_DIR into $VENV..."
if command -v uv >/dev/null 2>&1; then
    echo "Installer: uv pip (--python $PYTHON_BIN)"
    uv pip install --python "$PYTHON_BIN" -e "$PKG_DIR$EXTRAS"
else
    echo "Installer: pip"
    "$PYTHON_BIN" -m pip install --upgrade pip
    "$PYTHON_BIN" -m pip install -e "$PKG_DIR$EXTRAS"
fi

XAIR_BIN="$(dirname "$PYTHON_BIN")/xair"
[ -x "$XAIR_BIN" ] || XAIR_BIN="$(dirname "$PYTHON_BIN")/xair.exe"

echo ""
echo "Installation complete."
echo "  environment: $VENV"
echo "  xair:        $XAIR_BIN"
if [ -z "${VIRTUAL_ENV:-}" ]; then
    echo ""
    echo "Activate it with:"
    echo "  source \"$VENV/bin/activate\""
fi
echo ""
echo "Then run: xair --help"
