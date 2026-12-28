"""How the lab looks in PyLabRobot's 3D viewer: the views, the names, what a click says, and the liquids. The look itself is src/plr_look."""

import weakref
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


# ---- the views

# Where a person could stand: before the open door, at its right side, or over the machine. (name, eye, what it looks at) in mm on the deck, x to the
# right, y to the back, z up. Nothing is cut open in any of them: if something is in the way, the camera must go somewhere else.
START = ("Front", (242, -820, 537), (262, 215, 95))
BUTTONS = (("Like your film", (532, -270, 287), (192, 190, 37)),
           ("From above", (262, 130, 1080), (262, 180, 0)))
LOADED = "The loaded gels"
PLACES = (("Gel 1", (1,), (300, -190, 215), (175, 135, 20)),
          ("Gel 2", (2,), (430, -190, 215), (307, 135, 20)),
          (LOADED, (1, 2), (400, -260, 330), (243, 130, 10)),
          ("Samples and tubes", (7,), (330, 90, 215), (172, 285, 35)),
          ("Samples 7 to 12", (8,), (460, 90, 215), (305, 285, 35)),
          ("Tips", (10, 11), (400, 60, 330), (245, 380, 55)),
          ("Trash", (12,), (300, 60, 330), (440, 385, 40)))
BESIDE_THE_TIPS = (125, -300, 125)          # from the end of the tips to the camera: it stands inside the frame
BESIDE_A_CONTACT = (120, -230, 170)
NEVER_USED = "p300_multi_gen2"              # hangs on the other mount of the owner's robot, in every picture of the film


def look(lab) -> Addon:
    """`lab`: see run.py."""
    model, deck = lab.world.model, lab.world.deck
    hang_the_other_pipette(model)
    zero = deck.get_absolute_location()

    def place(name: str, eye: tuple, at: tuple) -> View:
        return View(name, eye=_moved(zero, eye), at=_moved(zero, at))
    corners = model.get_absolute_location(), model.get_absolute_location("r", "b", "t")
    whole = View("Whole machine", box=tuple((corner.x, corner.y, corner.z) for corner in corners), from_=(-0.55, -1, 0.42))
    places = [place(name, eye, at) for name, slots, eye, at in PLACES if all(deck.children[slot - 1].resource for slot in slots)]
    follow = [Follow(model.shaft(mount, 3).name, "the pipette", below=38, eye=BESIDE_THE_TIPS, also=_parts(model.mounts[mount], model)) for mount in lab.machine.pipettes]
    return better_look(place(*START), names={}, more=[*(place(*one) for one in BUTTONS), whole], places=places, follow=follow, furniture=("bench",),
                       spare=("",), near=BESIDE_A_CONTACT, one_machine=True)


def _moved(zero, point: tuple) -> tuple:
    return tuple(round(a + b, 1) for a, b in zip((zero.x, zero.y, zero.z), point))


def hang_the_other_pipette(model) -> None:
    """It takes no part in the protocol, but it belongs into the picture. It waits at the top of its mount."""
    for mount, pipette in model.pipettes.items():
        if pipette is None:
            model.pipettes[mount] = model._hang(mount, NEVER_USED)
            model.set_mount_z(mount, model.pipettes[mount].highest)


# ---- what a click says

def about(lab) -> dict[str, dict]:
    """Name in the tree -> title, product, what it is, facts. For info.js of src/cell/screen."""
    world, machine, protocol = lab.world, lab.machine, lab.protocol
    now = lab.now()
    told = {world.model.name: {"title": "Opentrons OT-2", "product": "Pipetting robot", "now": now, "lines": [],
                               "about": "Moves a pipette over the deck and pumps small volumes. The number of each slot stands on its deck."}}
    for mount, pipette in machine.pipettes.items():
        tips = len(pipette.tips)
        held = max((world.of(tip).volume for tip in pipette.tips.values()), default=0)
        one = {"title": "P20 8-Channel GEN2", "product": f"Pipette on the {mount} mount", "now": now, "lines": [],
               "about": "Eight nozzles, 9 mm apart, with one plunger motor: all eight always draw and give the same. 1 to 20 \u00b5L.",
               "facts": [["Tips", str(tips) if tips else "none"], ["In each tip", f"{held:.2f} \u00b5L" if tips else "\u2013"]]}
        for part in _parts(world.model.shaft(mount, 0).parent, world.model):
            told[part] = one
    for mount, pipette in world.model.pipettes.items():
        if pipette and mount not in machine.pipettes:
            told.update(dict.fromkeys(_parts(pipette, world.model), {"title": "P300 8-Channel GEN2", "product": f"Pipette on the {mount} mount", "now": "", "lines": [],
                                                                     "about": "For 20 to 300 \u00b5L. This protocol does not use it."}))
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

IN_GEL = (0.25, 0.3, 0.6)           # so much of its red, green and blue a sample shows in a gel well


def liquids(lab) -> Addon:
    hang_the_other_pipette(lab.world.model)
    shapes, of, gels = {}, {}, {}
    tip = next((spot.tip for rack in lab.world.racks for spot in rack.get_all_items() if spot.tip), None)
    if tip:
        shapes["tip"] = inside_of(tip)
    for place in lab.world.places:
        shape = inside_of(place.resource)
        key = next((key for key, known in shapes.items() if known == shape), f"shape {len(shapes)}")
        shapes[key], of[place.resource.name] = shape, key
        if place.resource.name.startswith("gel"):
            gels[place.resource.name] = round(place.resource.get_absolute_location(z="t").z, 2)
    data = {"shapes": shapes, "of": of, "gels": gels, "stands": _stands(lab), "things": list(about(lab))}
    return Addon("liquids", STATIC, {"now.json": lambda: {"levels": levels(lab), "view": _wanted.get(lab)}, "shapes.json": lambda: data})


def _stands(lab) -> list:
    """What stands on the deck, seen from above: [x, y, x, y] of two corners and the height of the deck, in mm of the room. For the soft shadow around it."""
    height = lab.world.deck.get_absolute_location().z
    things = [slot.resource for slot in lab.world.deck.children if getattr(slot, "resource", None)] + [lab.world.trash]
    corners = [(thing.get_absolute_location("l", "f"), thing.get_absolute_location("r", "b")) for thing in things]
    return [[round(v, 1) for v in (low.x, low.y, high.x, high.y, height)] for low, high in corners]


_wanted: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()       # lab -> [how often somebody asked, name of the view]


def go_to(lab, view: str = LOADED) -> None:
    """The camera of every open page goes to this view, once: for example to the loaded gels after the last step."""
    _wanted[lab] = [_wanted.get(lab, [0])[0] + 1, view]


def levels(lab) -> list:
    """Each tube, well and tip with a liquid: its name and its layers from below, [uL, colour or null for air]."""
    world, known = lab.world, lab.protocol.liquids
    colours, strong = {name: one.colour for name, one in known.items()}, {name: one.strong for name, one in known.items()}

    def colour_of(name: str, liquids: dict) -> str:
        """In a gel a sample is the darkest thing in the picture, as in the film: the dye lies on the dark ground of its slot. A ladder keeps its own colour."""
        colour = blend(liquids, colours, strong)
        in_gel = name.startswith("gel") and not any(liquid.startswith("ladder") for liquid in liquids)
        return _hex([part * dark for part, dark in zip(colour, IN_GEL)] if in_gel else colour)
    found = [[name, [[round(vessel.volume, 3), colour_of(name, vessel.liquids)]]] for name, vessel in list(world.vessels.items()) if vessel.volume > 0.01]
    for pipette in lab.machine.pipettes.values():
        for tip in list(pipette.tips.values()):
            layers = [[round(sum(layer.values()), 3), None if AIR in layer else _hex(blend(layer, colours, strong))] for layer in reversed(list(world.of(tip).layers))]
            if any(colour for _, colour in layers):
                found.append([tip.name, layers])
    return found


def _hex(colour) -> str:
    return "#" + "".join(f"{round(max(0, min(1, part)) * 255):02x}" for part in colour)
