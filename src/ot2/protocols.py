"""The protocols that this lab can show: `python -m src.ot2 list`. For a new one, write a class like `Gel` in gel.py."""

import inspect

from .gel import Gel
from .gels.in_lab import Gels

PROTOCOLS = {"gel": Gel, "gels": Gels}


def words_of_call(function, words, arguments: tuple, more: dict) -> str:
    """`words` gets those values of the call that it asks for by name."""
    given = inspect.signature(function).bind(*arguments, **more).arguments
    return words(**{name: given[name] for name in inspect.signature(words).parameters})
