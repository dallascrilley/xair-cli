"""Dry-run mixer: preview OSC traffic without contacting hardware.

``--dry-run`` used to short-circuit :meth:`xair.context.Context.connect` and
leave ``ctx.mixer`` as ``None``, so every command that touched the mixer raised
``AttributeError``. Instead of stubbing each command, this module builds the
*real* ``xair_api`` object graph and swaps only the UDP transport for a
recorder. Because the address logic is the real one, a previewed address is
exactly the address the mixer would have received.

Reads have no answer in dry-run (there is no mixer to answer them), so the
transport feeds a clearly-labelled placeholder reply back through the same
dispatcher a live mixer reply would travel through.

Precondition: single-threaded construction. ``build_dry_run_mixer`` swaps a
module-level global for the duration of the call, so a *real* ``XAirRemote``
built concurrently in another thread would get the non-transmitting transport.
The CLI builds exactly one mixer, on the main thread, so this holds; anything
that changes that must serialise around ``build_dry_run_mixer``.
"""

from __future__ import annotations

import contextlib
from typing import Any, Callable, Iterator, Optional, Sequence

import click

import xair_api
from xair_api import xair as xair_transport
from xair_api.xair import XAirRemote

#: Placeholder address used when --dry-run runs with no configured mixer IP.
DRY_RUN_IP = "0.0.0.0"

#: Placeholder scalar handed back for reads. There is no mixer to ask.
#: An int, because the mixer answers integer fields (colour, mode index) with
#: ints and some of them index a tuple; float-typed reads would misreport
#: those and blow up on the tuple lookups.
DRY_RUN_VALUE = 0

#: Placeholder name handed back for ``*/name`` reads.
DRY_RUN_NAME = ""

#: Prefix on every preview line, so dry-run output is greppable.
PREVIEW_PREFIX = "[dry-run]"


def _format_value(vals: Any) -> str:
    """Render an OSC payload the way it will be put on the wire."""
    if isinstance(vals, list):
        return " ".join(_format_value(v) for v in vals)
    if isinstance(vals, str):
        return f'"{vals}"'
    return str(vals)


class DryRunTransport:
    """Stand-in for ``OSCClientServer`` that previews instead of transmitting.

    It matches the surface ``XAirRemote`` uses: constructed with
    ``(address, dispatcher)``, then ``send_message`` / ``shutdown``. Nothing
    binds a socket, so dry-run works with no network at all.
    """

    def __init__(
        self,
        address: tuple[str, int],
        dispatcher: Any,
        model: str = "",
        echo: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.xr_address = address
        self._dispatcher = dispatcher
        self._model = model
        self._echo = echo if echo is not None else _echo_to_stderr
        #: Every (address, value) pair the CLI tried to send, in order.
        self.sent: list[tuple[str, Any]] = []

    def send_message(self, address: str, vals: Any) -> None:
        """Record and preview a message instead of sending it.

        ``vals is None`` is how ``XAirRemote.query`` asks for a value, so it is
        previewed as a read and answered with a placeholder.
        """
        self.sent.append((address, vals))
        if vals is None:
            self._echo(f"{PREVIEW_PREFIX} would query {address}")
            self._reply(address)
        else:
            self._echo(f"{PREVIEW_PREFIX} would send  {address} {_format_value(vals)}")

    def _reply(self, address: str) -> None:
        """Feed a placeholder reply through the dispatcher, as a mixer would."""
        for handler in self._dispatcher.handlers_for_address(address):
            handler.callback(address, *self._placeholder_reply(address))

    def _placeholder_reply(self, address: str) -> tuple[Any, ...]:
        """Values a mixer would have returned, clearly marked as fake."""
        if address == "/xinfo":
            return (self.xr_address[0], "dry-run", self._model, "dry-run")
        if address.endswith("/name"):
            return (DRY_RUN_NAME,)
        return (DRY_RUN_VALUE,)

    def shutdown(self) -> None:
        """No server thread to stop."""

    def server_close(self) -> None:
        """No socket to close."""


def _echo_to_stderr(line: str) -> None:
    """Preview to stderr so ``--json`` stdout stays machine-readable."""
    click.echo(line, err=True)


@contextlib.contextmanager
def _dry_run_transport(
    model: str, echo: Optional[Callable[[str], None]]
) -> Iterator[None]:
    """Swap the OSC transport class while the mixer object graph is built.

    ``XAirRemote.__init__`` looks the transport up as a module global, so this
    is the one interception point that does not require editing the vendored
    library.
    """
    original = xair_transport.OSCClientServer

    def factory(address: tuple[str, int], dispatcher: Any) -> DryRunTransport:
        return DryRunTransport(address, dispatcher, model=model, echo=echo)

    setattr(xair_transport, "OSCClientServer", factory)
    try:
        yield
    finally:
        setattr(xair_transport, "OSCClientServer", original)


def build_dry_run_mixer(
    model: str,
    ip: Optional[str] = None,
    echo: Optional[Callable[[str], None]] = None,
) -> XAirRemote:
    """Build a mixer that previews OSC messages instead of sending them.

    Args:
        model: Mixer model id (``XR18``, ``X32``, ...).
        ip: Configured mixer IP, if any. Only used to label the preview.
        echo: Sink for preview lines. Defaults to stderr.

    Returns:
        A real ``XAirRemote`` whose transport records and previews. It is not
        entered as a context manager, so no server thread is started and no
        connection is validated.
    """
    with _dry_run_transport(model, echo):
        # delay=0: query() sleeps waiting for a reply that is already synthetic.
        mixer = xair_api.connect(model, ip=ip or DRY_RUN_IP, delay=0.0)

    # A live connect validates by querying /xinfo; mirror that so `info` and
    # `status` have the same shape of data they would have when connected.
    mixer.query("/xinfo")
    return mixer


def sent_messages(mixer: object) -> Sequence[tuple[str, Any]]:
    """Return the messages a dry-run mixer captured (empty for a live one)."""
    transport = getattr(mixer, "server", None)
    if isinstance(transport, DryRunTransport):
        return transport.sent
    return ()
