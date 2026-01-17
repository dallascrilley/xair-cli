"""Tests for channel control dispatch table (REF-003)."""

import pytest

from xair.commands.channel import (
    CHANNEL_CONFIGS,
    ChannelConfig,
    _resolve_channel_object,
)


class TestChannelConfig:
    """Tests for ChannelConfig dataclass."""

    def test_channel_config_is_frozen(self):
        """ChannelConfig instances are immutable."""
        config = ChannelConfig(mixer_attr="test", display_name="Test")
        with pytest.raises(AttributeError):
            config.mixer_attr = "changed"

    def test_channel_config_requires_num_defaults_true(self):
        """requires_num defaults to True."""
        config = ChannelConfig(mixer_attr="test", display_name="Test")
        assert config.requires_num is True

    def test_channel_config_requires_num_can_be_false(self):
        """requires_num can be set to False."""
        config = ChannelConfig(
            mixer_attr="test", display_name="Test", requires_num=False
        )
        assert config.requires_num is False


class TestChannelConfigsTable:
    """Tests for CHANNEL_CONFIGS dispatch table."""

    def test_all_six_channel_types_exist(self):
        """All 6 channel types are in the dispatch table."""
        expected = {"strip", "bus", "lr", "dca", "fx", "fxreturn"}
        assert set(CHANNEL_CONFIGS.keys()) == expected

    def test_strip_config(self):
        """strip config is correct."""
        config = CHANNEL_CONFIGS["strip"]
        assert config.mixer_attr == "strip"
        assert config.display_name == "Channel"
        assert config.requires_num is True

    def test_bus_config(self):
        """bus config is correct."""
        config = CHANNEL_CONFIGS["bus"]
        assert config.mixer_attr == "bus"
        assert config.display_name == "Bus"
        assert config.requires_num is True

    def test_lr_config(self):
        """lr config is correct (no number required)."""
        config = CHANNEL_CONFIGS["lr"]
        assert config.mixer_attr == "lr"
        assert config.display_name == "Main L/R"
        assert config.requires_num is False

    def test_dca_config(self):
        """dca config is correct."""
        config = CHANNEL_CONFIGS["dca"]
        assert config.mixer_attr == "dca"
        assert config.display_name == "DCA"
        assert config.requires_num is True

    def test_fx_config(self):
        """fx config is correct."""
        config = CHANNEL_CONFIGS["fx"]
        assert config.mixer_attr == "fx"
        assert config.display_name == "FX"
        assert config.requires_num is True

    def test_fxreturn_config(self):
        """fxreturn config is correct."""
        config = CHANNEL_CONFIGS["fxreturn"]
        assert config.mixer_attr == "fxreturn"
        assert config.display_name == "FX Return"
        assert config.requires_num is True


class TestResolveChannelObject:
    """Tests for _resolve_channel_object function."""

    def test_unknown_channel_type_raises(self):
        """Unknown channel type raises ClickException."""
        import click
        from unittest.mock import MagicMock

        ctx = MagicMock()
        with pytest.raises(click.ClickException) as exc_info:
            _resolve_channel_object(ctx, "invalid", 1)
        assert "Unknown channel type" in str(exc_info.value)

    def test_strip_without_number_raises(self):
        """strip without number raises ClickException."""
        import click
        from unittest.mock import MagicMock

        ctx = MagicMock()
        with pytest.raises(click.ClickException) as exc_info:
            _resolve_channel_object(ctx, "strip", None)
        assert "number is required" in str(exc_info.value)

    def test_lr_without_number_succeeds(self):
        """lr without number succeeds."""
        from unittest.mock import MagicMock

        ctx = MagicMock()
        ctx.mixer.lr = MagicMock()
        result = _resolve_channel_object(ctx, "lr", None)
        assert result == ctx.mixer.lr

    def test_strip_out_of_range_raises(self):
        """strip out of range raises ClickException."""
        import click
        from unittest.mock import MagicMock

        ctx = MagicMock()
        ctx.mixer.strip = [MagicMock() for _ in range(18)]  # XR18 has 18 strips
        with pytest.raises(click.ClickException) as exc_info:
            _resolve_channel_object(ctx, "strip", 99)
        assert "out of range" in str(exc_info.value)
        assert "Channel 99" in str(exc_info.value)

    def test_strip_valid_returns_object(self):
        """Valid strip number returns correct object."""
        from unittest.mock import MagicMock

        ctx = MagicMock()
        mock_strips = [MagicMock(name=f"strip{i}") for i in range(18)]
        ctx.mixer.strip = mock_strips
        result = _resolve_channel_object(ctx, "strip", 5)
        assert result == mock_strips[4]  # 0-indexed

    def test_bus_valid_returns_object(self):
        """Valid bus number returns correct object."""
        from unittest.mock import MagicMock

        ctx = MagicMock()
        mock_buses = [MagicMock(name=f"bus{i}") for i in range(6)]
        ctx.mixer.bus = mock_buses
        result = _resolve_channel_object(ctx, "bus", 3)
        assert result == mock_buses[2]  # 0-indexed

    def test_dca_valid_returns_object(self):
        """Valid DCA number returns correct object."""
        from unittest.mock import MagicMock

        ctx = MagicMock()
        mock_dcas = [MagicMock(name=f"dca{i}") for i in range(4)]
        ctx.mixer.dca = mock_dcas
        result = _resolve_channel_object(ctx, "dca", 2)
        assert result == mock_dcas[1]  # 0-indexed

    def test_fx_valid_returns_object(self):
        """Valid FX number returns correct object."""
        from unittest.mock import MagicMock

        ctx = MagicMock()
        mock_fx = [MagicMock(name=f"fx{i}") for i in range(4)]
        ctx.mixer.fx = mock_fx
        result = _resolve_channel_object(ctx, "fx", 4)
        assert result == mock_fx[3]  # 0-indexed

    def test_fxreturn_valid_returns_object(self):
        """Valid FX return number returns correct object."""
        from unittest.mock import MagicMock

        ctx = MagicMock()
        mock_fxreturns = [MagicMock(name=f"fxreturn{i}") for i in range(4)]
        ctx.mixer.fxreturn = mock_fxreturns
        result = _resolve_channel_object(ctx, "fxreturn", 1)
        assert result == mock_fxreturns[0]  # 0-indexed

    def test_channel_one_indexed(self):
        """Channel numbers are 1-indexed (1 maps to index 0)."""
        from unittest.mock import MagicMock

        ctx = MagicMock()
        mock_strips = [MagicMock(name=f"strip{i}") for i in range(18)]
        ctx.mixer.strip = mock_strips
        result = _resolve_channel_object(ctx, "strip", 1)
        assert result == mock_strips[0]  # Channel 1 = index 0

    def test_range_error_includes_valid_range(self):
        """Out of range error includes the valid range."""
        import click
        from unittest.mock import MagicMock

        ctx = MagicMock()
        ctx.mixer.bus = [MagicMock() for _ in range(6)]
        with pytest.raises(click.ClickException) as exc_info:
            _resolve_channel_object(ctx, "bus", 10)
        assert "1-6" in str(exc_info.value)
