"""The arm of a robot before `setup()`, only in the picture.

A real STAR has its arm, its channels and its loader also while it is switched off. PyLabRobot makes them in `setup()`, so a page showed an empty frame until Play, and
then all of it came in one moment. Here a second robot of the same kind is set up beside, never shown and never asked again, and lends its parts to the picture: each time
the page is told what stands in the room, they hang in the robot for that moment. The model and the script never see them. They have the names and places
that the robot's own parts will have, so nothing jumps when those come.
"""

import contextlib
import logging
from typing import Callable, Dict, Iterator, List, Optional

from pylabrobot.hamilton.star import STAR, STARDevice, STARlet
from pylabrobot.resources import Resource


class Parked:
    def __init__(self, dress: Callable[[STARDevice], object]) -> None:
        self._dress = dress
        self._star: Optional[STARDevice] = None         # the one in the room
        self._parts: List[Resource] = []
        self._model: Optional[str] = None               # the deck has another front when there is a loader
        self._kept: Dict[tuple, tuple] = {}

    async def lend(self, star: STARDevice) -> None:
        """Call it when a robot comes into the room, before its `setup()`."""
        self._star, self._parts = star, []
        sort = star.deck.get_size_x(), star.name
        if sort not in self._kept:
            try:
                other = next(one for one in (kind(name=star.name, simulation=True) for kind in (STARlet, STAR)) if one.deck.get_size_x() == star.deck.get_size_x())
                before = set(map(id, other.deck.children))
                self._dress(other)
                await other.setup()
                self._kept[sort] = [part for part in other.deck.children if id(part) not in before], other.deck.model
            except Exception as error:                  # another kind of robot: then it is as it was, without an arm until setup()
                logging.getLogger(__name__).info("no parked arm for %s: %s", star.name, error)
                self._kept[sort] = [], star.deck.model
        self._parts, self._model = self._kept[sort]

    @contextlib.contextmanager
    def shown(self) -> Iterator[None]:
        """Never `await` in here."""
        deck = self._star.deck if self._star is not None else None
        there = {child.name for child in deck.children} if deck is not None else set()
        if deck is None or not self._parts or any(part.name in there for part in self._parts):          # its own parts have come
            yield
            return
        model, own = deck.model, list(deck.children)
        parents = [part.parent for part in self._parts]
        try:
            deck.children.extend(self._parts)
            deck.model = self._model
            for part in self._parts:
                part.parent = deck
            yield
        finally:
            deck.children[:] = own
            deck.model = model
            for part, parent in zip(self._parts, parents):
                part.parent = parent
