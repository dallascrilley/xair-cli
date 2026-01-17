#!/bin/bash
# Setup script for xair CLI

set -e

cd "$(dirname "$0")/xair-cli"

echo "Installing xair CLI..."

# Check for uv first, fall back to pip
if command -v uv &> /dev/null; then
    echo "Using uv..."
    uv pip install -e .
else
    echo "Using pip..."
    pip install -e .
fi

echo ""
echo "Installation complete! Run 'xair --help' to get started."
