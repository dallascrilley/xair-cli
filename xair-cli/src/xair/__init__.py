"""xair CLI - Control Behringer XAir/Midas MR mixers from the command line."""

from xair.main import cli, main
from xair.version import get_version

__all__ = ["cli", "main", "__version__"]
__version__ = get_version()
