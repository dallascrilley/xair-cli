"""Single source of truth for the CLI version.

The version is never hardcoded: it is read from the installed distribution
metadata, which is generated from ``pyproject.toml`` at build time. That keeps
``xair --version``, ``xair.__version__`` and the published wheel from drifting
apart. A source checkout that was never installed has no metadata, so it
reports an explicit sentinel instead of a stale literal.
"""

from importlib.metadata import PackageNotFoundError, version

#: Distribution name declared in pyproject.toml.
DIST_NAME = "dc-xair-cli"

#: Reported when the package metadata is unavailable (uninstalled checkout).
UNKNOWN_VERSION = "0+unknown"


def get_version() -> str:
    """Return the installed distribution version."""
    try:
        return version(DIST_NAME)
    except PackageNotFoundError:  # pragma: no cover - uninstalled checkout only
        return UNKNOWN_VERSION
