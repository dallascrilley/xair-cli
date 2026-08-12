"""Regression tests: the reported version must come from package metadata.

The CLI used to hardcode `version="2.4.3"` in main.py while
`xair.__version__` said "2.4.1", so a published wheel could carry one version
and report another. These tests fail if any version literal creeps back in.
"""

import re
from importlib.metadata import version as metadata_version
from pathlib import Path

from click.testing import CliRunner

import xair
from xair.main import cli
from xair.version import DIST_NAME, get_version

SRC = Path(__file__).resolve().parents[1] / "src" / "xair"
VERSION_LITERAL = re.compile(r"\d+\.\d+\.\d+")


def test_get_version_matches_installed_metadata():
    assert get_version() == metadata_version(DIST_NAME)


def test_package_dunder_version_matches_metadata():
    assert xair.__version__ == metadata_version(DIST_NAME)


def test_cli_version_flag_matches_metadata():
    result = CliRunner().invoke(cli, ["--version"])
    assert result.exit_code == 0
    assert result.output.strip() == f"xair, version {metadata_version(DIST_NAME)}"


def test_metadata_matches_pyproject():
    """The installed metadata must match the declared source of truth."""
    pyproject = (SRC.parents[1] / "pyproject.toml").read_text()
    declared = re.search(r'^version = "([^"]+)"', pyproject, re.MULTILINE)
    assert declared is not None
    assert metadata_version(DIST_NAME) == declared.group(1), (
        "Installed metadata is stale; reinstall the package "
        "(pip install -e .) after a version bump."
    )


def test_no_hardcoded_version_literals_in_cli_sources():
    """Nothing under src/xair may pin a version string."""
    offenders = []
    for path in SRC.rglob("*.py"):
        for lineno, line in enumerate(path.read_text().splitlines(), 1):
            if "version" not in line.lower():
                continue
            if VERSION_LITERAL.search(line) and "python_version" not in line:
                offenders.append(f"{path.name}:{lineno}: {line.strip()}")
    assert not offenders, "Hardcoded version literal(s): " + "; ".join(offenders)
