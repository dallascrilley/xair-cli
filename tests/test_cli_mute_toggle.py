"""Tests for mute toggle feature (Phase 8)."""

from xair_cli.cli import _parse_bool_value


class TestMuteToggle:
    """Tests for mute toggle functionality."""

    def test_parse_bool_value_function_exists(self):
        """_parse_bool_value function exists."""
        assert callable(_parse_bool_value)

    def test_parse_bool_value_toggle(self):
        """_parse_bool_value returns 'toggle' for toggle input."""
        result = _parse_bool_value("toggle", current=True)
        assert result is False  # Opposite of current

        result = _parse_bool_value("toggle", current=False)
        assert result is True  # Opposite of current

    def test_parse_bool_value_on(self):
        """_parse_bool_value returns True for 'on'."""
        result = _parse_bool_value("on", current=False)
        assert result is True

    def test_parse_bool_value_off(self):
        """_parse_bool_value returns False for 'off'."""
        result = _parse_bool_value("off", current=True)
        assert result is False
