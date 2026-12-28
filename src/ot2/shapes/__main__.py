"""python -m src.ot2.shapes: unpack every model of this lab that has changed, and take away what nobody needs any more."""

import pathlib

from src.ot2.protocols import PROTOCOLS

from . import HERE, is_packed, keep_sides, kept_at, kept_side, unpack


def models_of_the_lab() -> list[pathlib.Path]:
    """The files of all that the check looks at: what stands on the deck, and the pipettes."""
    from src.ot2.lab import model_with
    found = set()
    for kind in PROTOCOLS.values():
        protocol = kind()
        deck = protocol.deck(protocol.Choices(num_PCR_strips=12))
        model = model_with(deck, protocol.pipettes)
        things = [*deck.get_all_children()]
        for mount in protocol.pipettes:
            things += [model.mounts[mount], model.pipette(mount), model.pipette(mount).ejector]
        found |= {pathlib.Path(mesh["path"]) for thing in things if (mesh := getattr(thing, "mesh", None))}
    return sorted(path for path in found if path.name != "nothing.glb" and is_packed(path))


if __name__ == "__main__":
    needed = set()
    for path in models_of_the_lab():
        kept = kept_at(path.read_bytes())
        needed.add(kept)
        if not kept.is_file():
            print(f"{path.name} -> {unpack(path).name}")
        if kept_side(str(path), up=True) is None:
            keep_sides(str(path))
    for old in set(HERE.glob("*.npz")) - needed:
        old.unlink()
        print(f"{old.name} was of an older model: deleted")
