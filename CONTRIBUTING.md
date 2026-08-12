# Contributing

Thanks for taking a look. Issues and pull requests are welcome.

## Setup

The Python package lives in `xair-cli/`, one level below the repository root.
Run every development command from there.

```bash
git clone https://github.com/dallascrilley/xair-cli.git
cd xair-cli/xair-cli
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Or from the repository root, `./setup.sh --dev` does the same thing: it reuses
an activated virtualenv, otherwise creates `./.venv`, and installs the package
with the dev extras using `uv` if you have it and `pip` if you do not.

## Checks

CI runs these on every pull request, in this order. Run them locally first.

```bash
ruff check .
ruff format . --check
mypy .
pytest
python -m build
```

No mixer hardware is required. The test suite uses a mock mixer object and the
`--dry-run` recording transport, so `pytest` passes on a laptop with nothing
plugged in and no network.

## Pull requests

- Branch from `main` and keep one logical change per pull request.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/).
  Release Please reads them to generate the changelog and version bump, so
  `feat:` and `fix:` prefixes matter.
- Add or update tests for behavior changes.
- `README.md`, `LICENSE`, and `NOTICE` exist at the root and again in
  `xair-cli/`, kept byte-identical. The build backend only sees the inner
  copies and ships them in the package. If you edit one, edit both.
- Do not hand-edit `xair-cli/CHANGELOG.md` or the version in
  `xair-cli/pyproject.toml`. Release automation owns both.

## Third-party code

`xair-cli/lib/xair_api/` is a vendored copy of
[xair-api](https://github.com/onyx-and-iris/xair-api-python). Prefer sending
fixes that belong to the mixer API layer upstream. If a change has to land here,
say so in the pull request and keep the diff against upstream small. See
[NOTICE](NOTICE).

## Adding a mixer model

1. Add or adjust the kind map in `xair-cli/lib/xair_api/kinds.py`.
2. Add the model to the `--model` choices in `xair-cli/src/xair/main.py`.
3. Add tests covering the channel and bus counts for that model.

Model support is hard to verify without the hardware. Say in the pull request
which mixer you tested against.

## Reporting problems

Open an issue at https://github.com/dallascrilley/xair-cli/issues. Include the
mixer model, the `xair --version` output, and the command you ran. For security
issues see [SECURITY.md](SECURITY.md) instead.
