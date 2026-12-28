"""What is where in the lab, truly: mixtures in tubes and wells, and layers in tips.

A tip is a thin pipe, so what was drawn first stays on top: first the air gap, below it the sample. When the plunger goes down, the lowest layer
leaves first. In a tube everything mixes at once; how well three strokes really mix, nobody knows here.
"""

AIR = "air"
TINY = 1e-6         # uL: only rounding


class Vessel:
    """A tube or a well: liquid -> uL."""

    def __init__(self, **liquids: float):
        self.liquids = dict(liquids)

    @property
    def volume(self) -> float:
        return sum(self.liquids.values())

    def add(self, mixture: dict[str, float]) -> None:
        for liquid, volume in mixture.items():
            if liquid != AIR:                           # it bubbles out
                self.liquids[liquid] = self.liquids.get(liquid, 0) + volume

    def take(self, volume: float) -> dict[str, float]:
        """So much of the mixture. If there is less, the rest is air."""
        whole = self.volume
        got = min(volume, whole)
        share = got / whole if whole > TINY else 0
        mixture = {liquid: part * share for liquid, part in self.liquids.items()}
        self.liquids = {liquid: part - mixture[liquid] for liquid, part in self.liquids.items() if part - mixture[liquid] > TINY}
        if volume - got > TINY:
            mixture[AIR] = volume - got
        return mixture


class Layers:
    """The inside of a tip: the first layer is the highest one."""

    def __init__(self):
        self.layers: list[dict[str, float]] = []

    @property
    def volume(self) -> float:
        """Liquid and air: so far the plunger is up."""
        return sum(sum(layer.values()) for layer in self.layers)

    @property
    def liquid(self) -> float:
        return sum(volume for layer in self.layers for liquid, volume in layer.items() if liquid != AIR)

    def draw(self, mixture: dict[str, float]) -> None:
        """More from below. The same mixture as in the lowest layer makes that one longer."""
        for part in ({liquid: volume for liquid, volume in mixture.items() if liquid != AIR}, {AIR: mixture.get(AIR, 0)}):
            volume = sum(part.values())
            if volume <= 0:
                continue
            if self.layers and _same(self.layers[-1], part):
                for liquid, one in part.items():
                    self.layers[-1][liquid] = self.layers[-1].get(liquid, 0) + one
            else:
                self.layers.append(dict(part))

    def push(self, volume: float) -> list[dict[str, float]]:
        """So much leaves at the lower end: what came out, in this order."""
        out = []
        while volume > TINY and self.layers:
            lowest = self.layers[-1]
            whole = sum(lowest.values())
            share = min(volume / whole, 1)
            out.append({liquid: part * share for liquid, part in lowest.items()})
            if share >= 1 - 1e-9:
                self.layers.pop()
            else:
                self.layers[-1] = {liquid: part * (1 - share) for liquid, part in lowest.items()}
            volume -= whole * share
        return out


def _same(a: dict[str, float], b: dict[str, float]) -> bool:
    """The same liquids in the same shares."""
    whole_a, whole_b = sum(a.values()), sum(b.values())
    if whole_a <= 0 or whole_b <= 0:
        return False
    return all(abs(a.get(liquid, 0) / whole_a - b.get(liquid, 0) / whole_b) < 0.01 for liquid in a.keys() | b.keys())


def blend(mixture: dict[str, float], colours: dict[str, tuple[float, float, float]], strong: dict[str, float]) -> tuple[float, float, float]:
    """The colour of a mixture, 0 to 1 for red, green, blue. `strong`: a dye counts more than its volume."""
    parts = [(volume * strong.get(liquid, 1), colours[liquid]) for liquid, volume in mixture.items() if liquid != AIR and volume > 0]
    whole = sum(weight for weight, _ in parts)
    return tuple(sum(weight * colour[k] for weight, colour in parts) / whole for k in range(3)) if whole else (1, 1, 1)
