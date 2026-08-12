"""Regression tests for setup.sh (D3).

setup.sh used to run `uv pip install -e .` with no environment selected, which
hard-fails on any machine that has uv installed:

    error: No virtual environment found; run `uv venv` to create an environment

These tests run the real script against stub `uv`/`python3` executables on
PATH, so they check the script's logic without installing anything.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SETUP_SH = REPO_ROOT / "setup.sh"

pytestmark = pytest.mark.skipif(
    shutil.which("bash") is None or not SETUP_SH.exists(),
    reason="needs bash and the repository checkout (setup.sh is not packaged)",
)

# Interpreter planted inside a stub venv; logs its own argv like the stubs do.
VENV_PYTHON = '#!/usr/bin/env bash\\necho "$0 $*" >> "$STUB_LOG"\\n'

# A stub that appends its argv to $STUB_LOG and fakes the venv layout.
STUB = """#!/usr/bin/env bash
echo "{name} $*" >> "$STUB_LOG"
make_venv() {{
    mkdir -p "$1/bin"
    printf '{venv_python}' > "$1/bin/python"
    chmod +x "$1/bin/python"
}}
if [ "${{1:-}}" = "venv" ]; then
    make_venv "$2"
elif [ "${{1:-}}" = "-m" ] && [ "${{2:-}}" = "venv" ]; then
    make_venv "$3"
fi
exit 0
"""


def _stub_dir(tmp_path, names):
    """Create a PATH directory holding logging stubs for `names`."""
    bin_dir = tmp_path / "stubbin"
    bin_dir.mkdir(exist_ok=True)
    for name in names:
        stub = bin_dir / name
        stub.write_text(STUB.format(name=name, venv_python=VENV_PYTHON))
        stub.chmod(0o755)
    return bin_dir


def _run_setup(tmp_path, with_uv, extra_args=()):
    """Run setup.sh against a throwaway copy of the repo layout."""
    repo = tmp_path / "repo"
    (repo / "xair-cli").mkdir(parents=True)
    shutil.copy(SETUP_SH, repo / "setup.sh")
    (repo / "setup.sh").chmod(0o755)

    names = ["python3", "python"] + (["uv"] if with_uv else [])
    bin_dir = _stub_dir(tmp_path, names)
    log = tmp_path / "calls.log"
    log.write_text("")

    env = {
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "STUB_LOG": str(log),
        "HOME": str(tmp_path),
    }
    proc = subprocess.run(
        ["bash", str(repo / "setup.sh"), *extra_args],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(tmp_path),
    )
    return proc, log.read_text(), repo


def test_with_uv_installs_into_a_venv(tmp_path):
    """The uv path creates a venv and targets it explicitly."""
    proc, calls, repo = _run_setup(tmp_path, with_uv=True)
    assert proc.returncode == 0, proc.stderr
    assert f"uv venv {repo}/.venv" in calls
    # The original bug: `uv pip install -e .` with no environment selected.
    assert "uv pip install --python" in calls
    assert "uv pip install -e" not in calls


def test_without_uv_falls_back_to_venv_pip(tmp_path):
    """With no uv, the script uses python -m venv and that venv's pip."""
    proc, calls, repo = _run_setup(tmp_path, with_uv=False)
    assert proc.returncode == 0, proc.stderr
    assert f"python3 -m venv {repo}/.venv" in calls
    assert f"{repo}/.venv/bin/python -m pip install -e" in calls


def test_reports_what_it_did(tmp_path):
    """A contributor is told which environment was used and where xair is."""
    proc, _, repo = _run_setup(tmp_path, with_uv=True)
    assert "Installation complete." in proc.stdout
    assert f"environment: {repo}/.venv" in proc.stdout
    assert f"{repo}/.venv/bin/xair" in proc.stdout
    assert "source" in proc.stdout


def test_respects_an_activated_virtualenv(tmp_path):
    """An already-activated venv is used instead of creating a new one."""
    active = tmp_path / "active-venv"
    (active / "bin").mkdir(parents=True)
    python = active / "bin" / "python"
    python.write_text("#!/usr/bin/env bash\n")
    python.chmod(0o755)

    repo = tmp_path / "repo"
    (repo / "xair-cli").mkdir(parents=True)
    shutil.copy(SETUP_SH, repo / "setup.sh")
    bin_dir = _stub_dir(tmp_path, ["python3", "python", "uv"])
    log = tmp_path / "calls.log"
    log.write_text("")

    proc = subprocess.run(
        ["bash", str(repo / "setup.sh")],
        capture_output=True,
        text=True,
        env={
            "PATH": f"{bin_dir}:/usr/bin:/bin",
            "STUB_LOG": str(log),
            "HOME": str(tmp_path),
            "VIRTUAL_ENV": str(active),
        },
        cwd=str(tmp_path),
    )
    assert proc.returncode == 0, proc.stderr
    calls = log.read_text()
    assert f"Using the activated virtualenv: {active}" in proc.stdout
    assert f"uv pip install --python {active}/bin/python" in calls
    assert "uv venv" not in calls
    assert not (repo / ".venv").exists()


def test_dev_flag_requests_extras(tmp_path):
    """--dev installs the dev extras so the CI battery can run."""
    proc, calls, _ = _run_setup(tmp_path, with_uv=True, extra_args=("--dev",))
    assert proc.returncode == 0, proc.stderr
    assert "[dev]" in calls


def test_rejects_python_older_than_3_10(tmp_path):
    """A cold user on an old interpreter gets a clear message, not a resolver wall."""
    old_python = tmp_path / "old-python"
    old_python.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "$1" = "--version" ]; then echo "Python 3.9.6"; exit 0; fi\n'
        "exit 1\n"
    )
    old_python.chmod(0o755)

    repo = tmp_path / "repo"
    (repo / "xair-cli").mkdir(parents=True)
    shutil.copy(SETUP_SH, repo / "setup.sh")
    bin_dir = _stub_dir(tmp_path, ["python3"])

    proc = subprocess.run(
        ["bash", str(repo / "setup.sh")],
        capture_output=True,
        text=True,
        env={
            "PATH": f"{bin_dir}:/usr/bin:/bin",
            "STUB_LOG": str(tmp_path / "calls.log"),
            "HOME": str(tmp_path),
            "PYTHON": str(old_python),
        },
        cwd=str(tmp_path),
    )
    assert proc.returncode == 1
    assert "needs Python 3.10 or newer" in proc.stderr
    assert "PYTHON=" in proc.stderr


def test_unknown_flag_is_rejected(tmp_path):
    proc, _, _ = _run_setup(tmp_path, with_uv=True, extra_args=("--nope",))
    assert proc.returncode == 2
    assert "Unknown option" in proc.stderr


def test_script_is_executable():
    assert os.access(SETUP_SH, os.X_OK), "setup.sh must be executable"
