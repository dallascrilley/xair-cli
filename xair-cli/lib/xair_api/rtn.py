from .base import IRemoteObject
from .meta import mute_prop
from .shared import EQ, Config, Group, Mix, Preamp, Send


class IRtn(IRemoteObject):
    """Abstract Base Class for rtn"""

    pass


class AuxRtn(IRtn):
    """Concrete class for auxrtn"""

    @classmethod
    def make(cls, remote, index=None):
        """
        Factory function for auxrtn

        Creates a mixin of shared subclasses, sets them as class attributes.

        Returns an AuxRtn class of a kind.
        """
        AUXRTN_cls = type(
            f'AuxRtn{remote.kind}',
            (cls,),
            {
                **{
                    _cls.__name__.lower(): type(
                        f'{_cls.__name__}{remote.kind}', (_cls, cls), {}
                    )(remote, index)
                    for _cls in (
                        Config,
                        Preamp,
                        EQ.make_fourband(cls, remote),
                        Mix,
                        Group,
                    )
                },
                'send': tuple(
                    Send.make(cls, i, remote)
                    for i in range(remote.kind.num_bus + remote.kind.num_fx)
                ),
                'mute': mute_prop(),
            },
        )
        return AUXRTN_cls(remote, index)

    @property
    def address(self) -> str:
        return '/rtn/aux'


class FxRtn(IRtn):
    """Concrete class for fxrtn"""

    @classmethod
    def make(cls, remote, index):
        """
        Factory function for fxrtn

        Creates a mixin of shared subclasses, sets them as class attributes.

        Returns an FxRtn class of a kind.
        """
        FXRTN_cls = type(
            f'FxRtn{remote.kind}',
            (cls,),
            {
                **{
                    _cls.__name__.lower(): type(
                        f'{_cls.__name__}{remote.kind}', (_cls, cls), {}
                    )(remote, index)
                    for _cls in (
                        Config,
                        Preamp,
                        EQ.make_fourband(cls, remote, index),
                        Mix,
                        Group,
                    )
                },
                'send': tuple(
                    Send.make(cls, i, remote, index)
                    for i in range(remote.kind.num_bus + remote.kind.num_fx)
                ),
                'mute': mute_prop(),
            },
        )
        return FXRTN_cls(remote, index)

    @property
    def address(self) -> str:
        return f'/rtn/{self.index}'
