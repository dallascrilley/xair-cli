"""Tests for discover command (Phase 3).

discover_mixers puts a UDP broadcast on the wire. These tests stub the socket
layer so the suite has zero network egress: previously `test_discover_mixers_*`
called the real function, so running pytest broadcast to 255.255.255.255:10024
from every developer machine and every CI runner.
"""

import socket

import pytest
from click.testing import CliRunner

from xair.main import cli


class FakeSocket:
    """Stand-in for socket.socket that records calls and never opens one."""

    def __init__(self, family=None, type=None):
        self.family = family
        self.type = type
        self.sent: list[tuple[bytes, tuple]] = []
        self.options: list[tuple] = []
        self.timeout: float | None = None
        self.closed = False
        #: Payloads recvfrom hands back before it starts timing out.
        self.responses: list[tuple[bytes, tuple[str, int]]] = []

    def setsockopt(self, level, option, value):
        self.options.append((level, option, value))

    def settimeout(self, timeout):
        self.timeout = timeout

    def sendto(self, data, address):
        self.sent.append((data, address))
        return len(data)

    def recvfrom(self, bufsize):
        if self.responses:
            return self.responses.pop(0)
        raise socket.timeout()

    def close(self):
        self.closed = True


@pytest.fixture
def fake_socket(monkeypatch):
    """Replace socket.socket for the whole test, and hand back the instance.

    Patching the constructor rather than xair.discover means any *other* code
    reached during the test would also be caught, which is what makes the
    zero-egress claim checkable rather than assumed.
    """
    created: list[FakeSocket] = []

    def factory(family=None, type=None, *args, **kwargs):
        sock = FakeSocket(family, type)
        created.append(sock)
        return sock

    monkeypatch.setattr(socket, "socket", factory)
    return created


class TestDiscoverCommand:
    """Tests for xair discover command."""

    def test_discover_command_exists(self):
        """discover command is registered."""
        runner = CliRunner()
        result = runner.invoke(cli, ["--help"])
        assert "discover" in result.output

    def test_discover_help(self):
        """discover command has help text."""
        runner = CliRunner()
        result = runner.invoke(cli, ["discover", "--help"])
        assert result.exit_code == 0
        assert "Find" in result.output or "mixer" in result.output.lower()

    def test_discover_timeout_option(self):
        """discover command accepts --timeout option."""
        runner = CliRunner()
        result = runner.invoke(cli, ["discover", "--help"])
        assert "--timeout" in result.output


class TestDiscoverFunction:
    """Tests for discover_mixers function."""

    def test_discover_mixers_function_exists(self):
        """discover_mixers function is importable."""
        from xair.discover import discover_mixers

        assert callable(discover_mixers)

    def test_discover_mixers_returns_list(self, fake_socket):
        """discover_mixers returns a list when nothing answers."""
        from xair.discover import discover_mixers

        result = discover_mixers(timeout=0.01)
        assert result == []

    def test_discover_mixers_accepts_timeout(self, fake_socket):
        """discover_mixers accepts timeout parameter."""
        from xair.discover import discover_mixers

        result = discover_mixers(timeout=0.01)
        assert isinstance(result, list)

    def test_discover_broadcasts_xinfo_without_touching_the_network(self, fake_socket):
        """The broadcast goes to the stub, and the stub is the only socket."""
        from xair.discover import discover_mixers

        discover_mixers(timeout=0.01)

        assert len(fake_socket) == 1, "discover opened more than one socket"
        sock = fake_socket[0]
        assert sock.family == socket.AF_INET
        assert sock.type == socket.SOCK_DGRAM
        assert (socket.SOL_SOCKET, socket.SO_BROADCAST, 1) in sock.options
        assert sock.sent == [(b"/xinfo\x00\x00,\x00\x00\x00", ("<broadcast>", 10024))]
        assert sock.closed

    def test_discover_parses_a_responding_mixer(self, monkeypatch):
        """A stubbed reply is parsed into ip/name/model."""
        from xair.discover import discover_mixers

        # _parse_xinfo_response reads the 3rd and 4th non-empty strings as
        # name and model, after the OSC address and the type tag.
        payload = b"/xinfo\x00\x00,ss\x00\x00Board\x00\x00XR18\x00"
        sock = FakeSocket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.responses = [(payload, ("10.0.0.1", 10024))]
        monkeypatch.setattr(socket, "socket", lambda *a, **k: sock)

        result = discover_mixers(timeout=0.01)

        assert result == [{"ip": "10.0.0.1", "name": "Board", "model": "XR18"}]


def test_no_test_opens_a_real_socket(monkeypatch):
    """Guard: constructing a real socket in a test is a bug, so prove it fails.

    This is the spy that makes the zero-egress claim falsifiable -- if the
    fixture above ever stops being applied, discover_mixers raises instead of
    quietly broadcasting again.
    """
    from xair.discover import discover_mixers

    def explode(*args, **kwargs):
        raise AssertionError("test attempted to open a real socket")

    monkeypatch.setattr(socket, "socket", explode)

    with pytest.raises(AssertionError, match="real socket"):
        discover_mixers(timeout=0.01)
