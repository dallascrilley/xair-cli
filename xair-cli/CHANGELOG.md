# Changelog

## [2.4.5](https://github.com/dallascrilley/xair-cli/compare/v2.4.4...v2.4.5) (2026-08-12)


### Documentation

* retire the PyPI caveat, 2.4.4 is live ([#21](https://github.com/dallascrilley/xair-cli/issues/21)) ([2569974](https://github.com/dallascrilley/xair-cli/commit/2569974cbafea9554f84bd460da8db4f5d7f8810))

## [2.4.4](https://github.com/dallascrilley/xair-cli/compare/v2.4.3...v2.4.4) (2026-08-11)


### Bug Fixes

* negative and relative values parse on all channel commands (`fader -6`, `--6`, `+6`) ([#18](https://github.com/dallascrilley/xair-cli/issues/18))
* `--dry-run` previews every command family and puts nothing on the wire, including `discover` ([#18](https://github.com/dallascrilley/xair-cli/issues/18))
* misplaced global flags are rejected with a hint instead of being swallowed as values ([#18](https://github.com/dallascrilley/xair-cli/issues/18))
* `setup.sh` works with and without uv, inside and outside an activated virtualenv ([#18](https://github.com/dallascrilley/xair-cli/issues/18))
* `xair --version` reads from package metadata instead of a hardcoded literal ([#18](https://github.com/dallascrilley/xair-cli/issues/18))


### Documentation

* README/QUICKSTART PyPI install restored now that the published wheel matches the tree; root/package doc parity enforced by test ([#19](https://github.com/dallascrilley/xair-cli/issues/19))
* wheel now ships LICENSE and NOTICE, including the vendored xair_api license ([#19](https://github.com/dallascrilley/xair-cli/issues/19))

## [2.4.3](https://github.com/dallascrilley/xair-cli/compare/v2.4.2...v2.4.3) (2026-01-17)


### Documentation

* clarify install instructions ([#12](https://github.com/dallascrilley/xair-cli/issues/12)) ([ad3972e](https://github.com/dallascrilley/xair-cli/commit/ad3972e08d5fcf732e637646c899ee512df89da7))

## [2.4.2](https://github.com/dallascrilley/xair-cli/compare/v2.4.1...v2.4.2) (2026-01-17)


### Bug Fixes

* resolve mypy type errors ([e5c9546](https://github.com/dallascrilley/xair-cli/commit/e5c954685f3da28bed1232046bfa50c64614e992))
* resolve mypy type errors ([4ff8e1c](https://github.com/dallascrilley/xair-cli/commit/4ff8e1c67f8728052a3f39b7620abd4800cc382b))


### Documentation

* fix install instructions ([c2b5a25](https://github.com/dallascrilley/xair-cli/commit/c2b5a258886437b6b740967ba3a5ba3d6c84a13d))
* fix install instructions ([1d8ea64](https://github.com/dallascrilley/xair-cli/commit/1d8ea6411c5bdf78a887770cb5cac62f56fe5b5a))
