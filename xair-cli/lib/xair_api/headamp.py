from . import util
from .base import IRemoteObject


class IHeadAmp(IRemoteObject):
    """Abstract Base Class for headamps"""

    pass


class HeadAmp(IHeadAmp):
    """Concrete class for headamps"""

    @property
    def address(self) -> str:
        return f'/headamp/{str(self.index).zfill(2)}'

    @property
    def gain(self) -> float:
        return round(util.lin_get(-12, 60, self.getter('gain')[0]), 1)

    @gain.setter
    def gain(self, val: float):
        self.setter('gain', util.lin_set(-12, 60, val))

    @property
    def phantom(self) -> bool:
        return self.getter('phantom')[0] == 1

    @phantom.setter
    def phantom(self, val: bool):
        self.setter('phantom', 1 if val else 0)
