"""The README promises root and package copies of the doc files are
byte-identical, and the build backend ships only the inner copies. Nothing
else enforces that promise: PR #18 shipped a root README whose dry-run
safety section never reached the inner copy, so the wheel's README lacked
the guarantee entirely. Skipped when the repo root is absent (sdist/wheel
installs), since the invariant is about the repository, not the artifact.
"""

from pathlib import Path

import pytest

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PACKAGE_ROOT.parent

PAIRED_FILES = ["README.md", "LICENSE", "NOTICE"]


@pytest.mark.parametrize("name", PAIRED_FILES)
def test_root_and_package_copies_are_byte_identical(name: str) -> None:
    root_copy = REPO_ROOT / name
    package_copy = PACKAGE_ROOT / name
    if not root_copy.exists():
        pytest.skip(f"{name}: no repo root above the package (artifact install)")
    assert package_copy.exists(), f"{name} missing from the package directory"
    assert root_copy.read_bytes() == package_copy.read_bytes(), (
        f"{name} differs between repo root and xair-cli/. The README promises "
        f"these are byte-identical and the wheel ships only the inner copy; "
        f"sync them (root is usually the edited one): cp {name} xair-cli/{name}"
    )
