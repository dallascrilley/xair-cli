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
                    cfg = tomllib.load(f)
            except tomllib.TOMLDecodeError as e:
                raise ConfigError(f"Invalid TOML in {path}: {e}") from e
            except UnicodeDecodeError as e:
                raise ConfigError(f"{path} is not valid UTF-8 text: {e}") from e
            except OSError as e:
                raise ConfigError(f"Cannot read {path}: {e}") from e
            _validate(cfg, path)
            return cfg
    return {}


def _validate(cfg: dict[str, Any], path: Path) -> None:
    """Check the shape the CLI relies on.

    Valid TOML can still be the wrong shape — `connection = "192.168.1.50"`
    parses fine and then fails with an AttributeError deep in the callback.
    """
    for section in ("connection", "defaults"):
        value = cfg.get(section)
        if value is not None and not isinstance(value, dict):
            raise ConfigError(
                f"Invalid config in {path}: [{section}] must be a table, "
                f"got {type(value).__name__}. Expected:\n"
                f"  [{section}]\n"
                f'  ip = "192.168.1.50"'
            )
