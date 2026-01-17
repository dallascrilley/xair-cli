from .base import IRemoteObject
from .meta import mute_prop
from .shared import EQ, GEQ, Config, Dyn, Insert, Mix


class ILR(IRemoteObject):
    """Abstract Base Class for lr"""

    pass


class LR(ILR):
    """Concrete class for lr"""

    @classmethod
    def make(cls, remote, index=None):
        """
        Factory function for LR

        Creates a mixin of shared subclasses, sets them as class attributes.

        Returns an LR class of a kind.
        """
        LR_cls = type(
            f'LR{remote.kind}',
            (cls,),
            {
                **{
                    _cls.__name__.lower(): type(
                        f'{_cls.__name__}{remote.kind}', (_cls, cls), {}
                    )(remote, index)
                    for _cls in (
                        Config,
                        Dyn,
                        Insert,
                        GEQ.make(),
                        EQ.make_sixband(cls, remote, index),
                        Mix,
                    )
                },
                'mute': mute_prop(),
            },
        )
        return LR_cls(remote, index)

    @property
    def address(self) -> str:
        return '/lr'
