"""Configuration loading and management."""

from pathlib import Path
from typing import Optional, Any

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib  # type: ignore[import-not-found]

# Default config paths (XDG)
CONFIG_PATHS = [
    Path.cwd() / "xair.toml",
    Path.cwd() / "config.toml",
    Path.home() / ".config" / "xair" / "config.toml",
]

DEFAULT_CONFIG = """\
# xair CLI configuration

[connection]
# ip = "192.168.1.50"
# model = "XR18"

[defaults]
# timeout = 5.0
"""


class ConfigError(Exception):
    """Raised when a config file exists but cannot be read."""


def load_config(config_path: Optional[Path] = None) -> dict[str, Any]:
    """Load configuration from TOML file.

    Raises:
        ConfigError: The file exists but is not valid TOML, or cannot be read.
            Callers surface this as a normal CLI error; a corrupt config must
            not produce a raw tomllib traceback.
    """
    paths = [config_path] if config_path else CONFIG_PATHS
    for path in paths:
        if path and path.exists():
            try:
                with open(path, "rb") as f:
                    return tomllib.load(f)
            except tomllib.TOMLDecodeError as e:
                raise ConfigError(f"Invalid TOML in {path}: {e}") from e
            except OSError as e:
                raise ConfigError(f"Cannot read {path}: {e}") from e
    return {}
