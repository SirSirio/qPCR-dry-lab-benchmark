"""How the lab looks in PyLabRobot's 3D viewer: the views, the names, what a click says, and the liquids. The look itself is src/plr_look."""

from pathlib import Path

from pylabrobot.resources import Resource, Tip

from src.cell.screen.run_panel import PICK
from src.cell.screen.run_panel import STATIC as PANEL
from src.plr_collisions.front import Addon
from src.plr_look import Follow, View, better_look

from .insides import inside_of
from .liquids import AIR, blend

STATIC = Path(__file__).parent / "static"
# A click takes the smallest thing that has something to say about itself: a tube, a tip rack, a part of the machine. See `about`.
PICK_THING = """export function pick(event) {
  const hit = pickPart(event);
  if (!hit) return hit;
  for (let at = hit.index; at >= 0; at = world.parentOf[at]) if (window.ot2Things?.has(world.names[at])) return { index: at };
  return hit;
}

function pickPart(event) {"""
INFO = {"/tools.js": (PICK, PICK_THING)}
GLIDE = Addon("look", PANEL, changes=INFO)

WORDS = {"silent": "The program does not answer just now.",
         "real_title": "So fast lab time really runs just now.",
         "time_title": "Lab time: how long the real robot would need for the same.",
         "list_title": "The protocol was tried out once, without waiting, to make this list.",
         "hint": "Click a thing: what it is, and what is in it."}


def box_of(things: list[Resource], more: float = 0, above: float = 0) -> tuple:
    corners = [thing.get_absolute_location(x, y, z) for thing in things for x in "lr" for y in "fb" for z in "bt"]
    low, high = ([edge(getattr(corner, axis) for corner in corners) for axis in "xyz"] for edge in (min, max))
    return tuple(v - more for v in low), tuple(v + more + (above if k == 2 else 0) for k, v in enumerate(high))


def wider(box: tuple, front: float, back: float) -> tuple:
    """The buttons lie over the lower edge of the picture."""
    (x, y, z), high = box
    return (x, y - front, z), (high[0], high[1] + back, high[2])


def look(lab) -> Addon:
    """`lab`: see run.py."""
    model, deck = lab.world.model, lab.world.deck
    machine = box_of([model])
    slots = [holder for holder in deck.children]
    front = View("Front", box=machine, from_=(0, -1, 0.12))
    top = View("Deck from above", box=wider(box_of(slots), front=70, back=10), from_=(0, -0.05, 1), open_=95, whole=deck.name)
    places = [View(name, box=box_of([lab.world.deck.children[slot - 1].resource for slot in some if deck.children[slot - 1].resource], 8, above), from_=from_, whole=deck.name)
              for name, some, above, from_ in PLACES if any(deck.children[slot - 1].resource for slot in some)]
    follow = [Follow(lab.world.model.shaft(mount, 3).name, "the pipette", 85, 38, (-0.75, -1, 0.42), whole=(lab.world.model.mounts[mount].name, deck.name)) for mount in lab.machine.pipettes]
    return better_look(View("Whole machine", box=machine, from_=(-0.55, -1, 0.42)), names={}, more=[front, top], places=places, follow=follow,
                       furniture=("bench",))


# Name, slots, mm above them that must be in the picture, and from where one looks.
PLACES = (("Gel 1", (1,), 45, (-0.45, -1, 0.75)), ("Gel 2", (2,), 45, (-0.2, -1, 0.75)), ("Samples and tubes", (7,), 45, (-0.35, -1, 0.7)),
          ("Samples 7 to 12", (8,), 45, (-0.3, -1, 0.7)), ("Tips", (10, 11), 40, (-0.35, -1, 0.8)), ("Trash", (12,), 40, (-0.55, -1, 0.95)))


# ---- what a click says

def about(lab) -> dict[str, dict]:
    """Name in the tree -> title, product, what it is, facts. For info.js of src/cell/screen."""
    world, machine, protocol = lab.world, lab.machine, lab.protocol
    now = lab.now()
    told = {world.model.name: {"title": "Opentrons OT-2", "product": "Pipetting robot", "now": now, "lines": [],
                               "about": "Moves a pipette over the deck and pumps small volumes. The name of each slot is printed on its deck."}}
    for mount, pipette in machine.pipettes.items():
        tips = len(pipette.tips)
        held = max((world.of(tip).volume for tip in pipette.tips.values()), default=0)
        one = {"title": "P20 8-Channel GEN2", "product": f"Pipette on the {mount} mount", "now": now, "lines": [],
               "about": "Eight nozzles, 9 mm apart, with one plunger motor: all eight always draw and give the same. 1 to 20 \u00b5L.",
               "facts": [["Tips", str(tips) if tips else "none"], ["In each tip", f"{held:.2f} \u00b5L" if tips else "\u2013"]]}
        for part in _parts(world.model.shaft(mount, 0).parent, world.model):
            told[part] = one
    for place in world.places:
        name = place.resource.name
        inside = world.vessels[name].liquids
        told[name] = {"title": protocol.thing(name)[0].upper() + protocol.thing(name)[1:], "product": "", "now": "", "lines": [],
                      "about": protocol.what_is(name), "facts": [["Holds", _mixture(inside, protocol)]]}
    for rack in world.racks:
        left = sum(spot.tip is not None for spot in rack.get_all_items())
        told[rack.name] = {"title": protocol.thing(rack.name)[0].upper() + protocol.thing(rack.name)[1:], "product": "Opentrons 96 Filter Tip Rack 20 \u00b5L",
                           "now": "", "lines": [], "about": "Each strip takes one column of fresh tips. Single tips come from the last column.",
                           "facts": [["Tips left", f"{left} of 96"]]}
    trash = world.trash
    told[trash.name] = told[trash.parent.name] = {"title": "Trash", "product": "Fixed trash of the OT-2", "now": "", "lines": [], "about": "Used tips fall in here.",
                                                 "facts": [["Tips in it", str(sum(isinstance(child, Tip) for child in trash.children))]]}
    return {**told, **{name: {"now": "", "lines": [], "product": "", **one} for name, one in lab.parts_about.items() if name not in told}}


def _parts(thing: Resource, stop: Resource) -> list[str]:
    """The carriage of a pipette and all of its parts."""
    return [thing.name, *(child.name for child in thing.get_all_children() if not isinstance(child, Tip))]


def _mixture(liquids: dict[str, float], protocol) -> str:
    parts = [f"{volume:.2f} \u00b5L {protocol.liquids[liquid].name}" for liquid, volume in sorted(liquids.items(), key=lambda pair: -pair[1]) if volume >= 0.005]
    return ", ".join(parts) or "nothing"


# ---- the liquids

def liquids(lab) -> Addon:
    shapes, of = {}, {}
    tip = next((spot.tip for rack in lab.world.racks for spot in rack.get_all_items() if spot.tip), None)
    if tip:
        shapes["tip"] = inside_of(tip)
    for place in lab.world.places:
        shape = inside_of(place.resource)
        key = next((key for key, known in shapes.items() if known == shape), f"shape {len(shapes)}")
        shapes[key], of[place.resource.name] = shape, key
    data = {"shapes": shapes, "of": of, "things": list(about(lab))}
    return Addon("liquids", STATIC, {"now.json": lambda: levels(lab), "shapes.json": lambda: data})


def levels(lab) -> list:
    """Each tube, well and tip with a liquid: its name and its layers from below, [uL, colour or null for air]."""
    world, known = lab.world, lab.protocol.liquids
    colours, strong = {name: one.colour for name, one in known.items()}, {name: one.strong for name, one in known.items()}
    found = [[name, [[round(vessel.volume, 3), _hex(blend(vessel.liquids, colours, strong))]]] for name, vessel in list(world.vessels.items()) if vessel.volume > 0.01]
    for pipette in lab.machine.pipettes.values():
        for tip in list(pipette.tips.values()):
            layers = [[round(sum(layer.values()), 3), None if AIR in layer else _hex(blend(layer, colours, strong))] for layer in reversed(list(world.of(tip).layers))]
            if any(colour for _, colour in layers):
                found.append([tip.name, layers])
    return found


def _hex(colour) -> str:
    return "#" + "".join(f"{round(max(0, min(1, part)) * 255):02x}" for part in colour)
