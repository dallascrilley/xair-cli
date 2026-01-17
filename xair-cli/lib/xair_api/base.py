"""Base classes for XAir API components."""

import abc
import logging
from typing import Any, Optional, Sequence

logger = logging.getLogger(__name__)


class IRemoteObject(abc.ABC):
    """Abstract base class for all mixer components that communicate via OSC.

    This base class provides the common interface for all channel types
    (Strip, Bus, LR, DCA, FX, Return, Headamp) to communicate with the mixer.

    Subclasses must implement the `address` property to define their OSC path.
    """

    def __init__(self, remote, index: Optional[int] = None):
        """Initialize a remote object.

        Args:
            remote: The mixer remote connection.
            index: The 0-based index of this object. If None, index attribute
                   is not set (used by LR which has no index).
        """
        self._remote = remote
        if index is not None:
            self.index = index + 1
        self.logger = logger.getChild(self.__class__.__name__)

    def getter(self, param: str) -> Sequence[Any]:
        """Query a parameter value from the mixer.

        Args:
            param: The parameter name to query.

        Returns:
            The parameter value(s) from the mixer.
        """
        return self._remote.query(f'{self.address}/{param}')

    def setter(self, param: str, val: object) -> None:
        """Set a parameter value on the mixer.

        Args:
            param: The parameter name to set.
            val: The value to set.
        """
        self._remote.send(f'{self.address}/{param}', val)

    @property
    @abc.abstractmethod
    def address(self) -> str:
        """The OSC address path for this object.

        Must be implemented by subclasses to return the appropriate path
        (e.g., '/ch/01', '/bus/01', '/lr', '/dca/1').
        """
        raise NotImplementedError
