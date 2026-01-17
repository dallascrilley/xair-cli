"""Constants used throughout the xair CLI."""

from enum import Enum

# Exit codes
EXIT_SUCCESS = 0
EXIT_ERROR = 1
EXIT_USAGE = 2
EXIT_CONNECTION = 3
EXIT_NOT_FOUND = 4
EXIT_TIMEOUT = 5
EXIT_MIXER_ERROR = 6


class ChannelType(str, Enum):
    """Enumeration of mixer channel types.

    Inherits from str to allow direct use as dictionary keys and string comparisons.
    Values match the mixer attribute names for consistency.
    """

    STRIP = "strip"
    BUS = "bus"
    LR = "lr"
    DCA = "dca"
    FX = "fx"
    FXRETURN = "fxreturn"
