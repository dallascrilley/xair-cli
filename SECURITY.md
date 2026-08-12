# Security

## Reporting a vulnerability

Report privately through the repository's **Security** tab, using "Report a
vulnerability" to open a draft GitHub Security Advisory.

If that option is not available to you, open a normal issue that says only that
you have a security report and asks for a private channel. Do not put reproduction
steps or exploit details in a public issue.

Expect an acknowledgement within seven days. This is a single-maintainer side
project, so there is no formal SLA beyond that.

## Supported versions

Only the latest release published to PyPI as `dc-xair-cli` receives fixes.

## Threat model

Worth stating plainly, because it shapes what counts as a vulnerability here.

X-Air and MR mixers expose an unauthenticated OSC-over-UDP control surface.
There is no login, no token, and no transport encryption in the protocol itself.
Anyone who can reach the mixer's IP on the control port can change its state.
That is a property of the mixer firmware, not of this tool, and this tool cannot
fix it. Keep mixers on a trusted network segment.

In scope for a report:

- Code execution or file write triggered by mixer responses, config files,
  batch files, or command arguments
- Path traversal in `xair docs` or `xair batch` file handling
- Credentials or private data written to logs, output, or config files

Out of scope:

- The mixer protocol being unauthenticated
- Anything that requires already having control of the mixer's network
- Denial of service against a mixer you are authorized to control

## Handling

This tool sends and receives OSC messages and reads a TOML config file from
`~/.config/xair/config.toml`. It stores no credentials and makes no outbound
network calls other than to the mixer IP you configure.
