"""Bloc 6 quality control plane — bounded offline implementation.

The frozen vocabulary (:mod:`~crypto_sensor_fabric.quality.enums`) and the frozen
decision models (:mod:`~crypto_sensor_fabric.quality.models`) are re-exported
here.  Behaviour modules are imported by their own path
(``quality.quorum``, ``quality.routing``, ...) instead of being eagerly imported,
so that every staged checkpoint commit is independently importable and no
checkpoint depends on a later one existing.

The re-export is lazy via PEP 562 ``__getattr__``: adding a behaviour module
never requires editing this file, and importing ``quality`` never pulls a module
whose checkpoint has not been built.
"""

from __future__ import annotations

from . import enums as enums
from . import models as models
from .enums import __all__ as _ENUM_EXPORTS
from .models import __all__ as _MODEL_EXPORTS

__all__ = [*_ENUM_EXPORTS, *_MODEL_EXPORTS]

_MODULES = (enums, models)


def __getattr__(name: str) -> object:
    for module in _MODULES:
        if name in module.__all__:
            return getattr(module, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
