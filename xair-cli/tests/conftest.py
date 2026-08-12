"""Shared test setup.

The CLI reads connection settings from the environment and from config files
in the user's home and current directory. Tests must not depend on whichever
of those a developer happens to have, so every test runs against an empty
configuration unless it opts in explicitly.
"""

import pytest


@pytest.fixture(autouse=True)
def isolated_config(monkeypatch):
    """Hide developer config files and XAIR_* environment variables."""
    monkeypatch.setattr("xair.config.CONFIG_PATHS", [])
    for var in ("XAIR_IP", "XAIR_MODEL", "XAIR_TIMEOUT"):
        monkeypatch.delenv(var, raising=False)
