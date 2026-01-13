# Task Plan: xair CLI Improvements

## Goal

Implement 12 CLI improvements to enhance scriptability, discoverability, and UX for the xair mixer control CLI.

## Phases

### Phase 1: Global Flag Additions

- [x] 1.1 Add `--no-color` flag with `NO_COLOR` env var support
- [x] 1.2 Add `-v, --verbose` flag for debug output
- [x] 1.3 Add `--timeout` flag with `XAIR_TIMEOUT` env var
- [x] 1.4 Add `--dry-run` flag for command preview

### Phase 2: Output Modes

- [x] 2.1 Add `--plain` output mode for line-based stable output
- [x] 2.2 Update Context.output() to support all three modes

### Phase 3: Discovery Command

- [x] 3.1 Implement UDP broadcast discovery
- [x] 3.2 Add `xair discover` command with `--timeout` option

### Phase 4: Scene UX Improvements

- [x] 4.1 Add `--name` option to `scene save`
- [x] 4.2 Add `scene show <N>` command
- [x] 4.3 Add confirmation prompt for `scene load` with `--force` bypass

### Phase 5: Batch Command

- [x] 5.1 Implement `xair batch` command for stdin/file input
- [x] 5.2 Add `--continue-on-error` flag
- [x] 5.3 Support comment lines and blank lines

### Phase 6: Shell Completions

- [x] 6.1 Add `xair completion <shell>` command
- [x] 6.2 Support bash, zsh, fish shells

### Phase 7: Config Commands

- [x] 7.1 Add `xair config show` command
- [x] 7.2 Add `xair config init` command with `--path` option

### Phase 8: Mute Toggle

- [x] 8.1 Add `toggle` value support for mute property (\_parse_bool_value helper)

### Phase 9: Relative Fader Adjustments

- [x] 9.1 Detect `+N` syntax for relative adjustments
- [x] 9.2 Read current value, apply delta, set new value

### Phase 10: Multi-Channel Operations

- [x] 10.1 Parse range syntax (`1-4`)
- [x] 10.2 Parse list syntax (`1,3,5`)
- [x] 10.3 Parse `all` keyword
- [x] 10.4 Apply operation to multiple channels

### Phase 11: Improved Help Text

- [x] 11.1 Add property reference to channel commands
- [x] 11.2 Add more examples to each command

### Phase 12: Exit Code Refinement

- [x] 12.1 Add `EXIT_TIMEOUT = 5` for timeout-specific errors
- [x] 12.2 Update connection error handling to use specific codes

## Key Questions

1. Does xair_api support UDP broadcast discovery? → Need to check
2. What's the OSC path for scene names? → `/-snap/{N}/name`
3. Does Click's shell_completion require extra setup? → Built-in since Click 8.0

## Decisions Made

- Use Click's built-in shell completion (no external deps)
- Plain output format: `key=value` (no spaces, easy to parse)
- Batch command reads from stdin by default, file with `--file`

## Errors Encountered

(None yet)

## Status

**COMPLETE** - All 12 phases implemented, 45 tests passing
