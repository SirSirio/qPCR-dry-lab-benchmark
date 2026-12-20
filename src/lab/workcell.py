"""The simulated workcell: a Hamilton STARlet with its deck, labware and docked instruments.

This is the only module in the project that knows PyLabRobot's import paths for resources and
devices. Everything else receives a `Workcell` and works through its fields.

Measured facts this module relies on (see docs/RESEARCH-NOTES.md):
- Construction order is load-bearing: deck -> LiquidHandler -> STARlet. The LiquidHandler takes
  the deck as its child, and the STARlet takes it back; `lh.deck` keeps working either way.
- `lh.move_plate` refuses any destination outside the deck's subtree, so the sealer dock and the
  cycler are children of the deck.
- The chatterbox backend never drives the iSWAP. The arm's motion lives in the twin
  (`src/twin/motion.py`); here the fingers' offset from the elbow is read from the arm.

The two instruments are real products at their real outer sizes (sources in
docs/RESEARCH-NOTES.md, "Real sealer and qPCR machine for a STARlet"): the Hamilton Plate Sealer
lies across the back-left of the deck, and a Bio-Rad CFX Opus 96 stands beside the robot on its
left, on a shelf below the bench, where the iSWAP reaches with the gripper facing left. Where the
plate sits inside each is not published: those positions are ESTIMATES, chosen inside the reach.
"""

import asyncio
from dataclasses import dataclass

from pylabrobot.hamilton.star.device import STARlet, STARDevice
from pylabrobot.legacy.liquid_handling import LiquidHandler
from pylabrobot.legacy.liquid_handling.standard import GripDirection
from pylabrobot.legacy.liquid_handling.backends.chatterbox import LiquidHandlerChatterboxBackend
from pylabrobot.legacy.sealing import Sealer
from pylabrobot.legacy.thermocycling import Thermocycler, ThermocyclerChatterboxBackend
from pylabrobot.resources import set_volume_tracking
from pylabrobot.resources.carrier import PlateHolder
from pylabrobot.resources.coordinate import Coordinate
from pylabrobot.resources.hamilton import (
    STARLetDeck,
    Trough_CAR_4R200_A00,
    hamilton_1_trough_200mL_Vb,
    hamilton_96_tiprack_300uL_filter,
    hamilton_plate_carrier_L5_ac,
    hamilton_tip_carrier_L5,
    hamilton_tube_carrier_32_a00_insert_eppendorf_1_5mL,
)
from pylabrobot.resources.hamilton.hamilton_decks import HamiltonSTARDeck
from pylabrobot.resources.biorad import biorad_96_wellplate_200uL_Vb
from pylabrobot.resources.eppendorf import eppendorf_tube_1500uL_Vb
from pylabrobot.resources.plate import Plate
from pylabrobot.resources.resource import Resource
from pylabrobot.resources.resource_holder import ResourceHolder
from pylabrobot.resources.tip_rack import TipRack
from pylabrobot.resources.trough import Trough
from pylabrobot.resources.tube import Tube
from pylabrobot.visualizer3D.facility import Facility

from src.lab.instruments import SimulatedSealerBackend

# How far below the plate's top edge the fingers close, in mm.
GRIP_DEPTH_MM = 5.0

# Hamilton Plate Sealer 93005-01 (adhesive seals; optically clear seal 67765-01 for qPCR):
# 580 W x 128.5 D x 124 H mm (Hamilton integrated-devices brochure 2024, pp. 28-29). Lies along X
# across the back-left of the deck and over its left edge, as Hamilton/QIAGEN's STAR layout
# drawing shows it; its back against the cable duct (deck y 557).
SEALER_SIZE = (580.0, 128.5, 124.0)
SEALER_LOCATION = Coordinate(-347.015, 428.5, 100.0)      # deck frame; z 100 is the deck surface
# ESTIMATE: the open-top nest at the deck end, 10 mm in from that end, its floor 10 mm under the top.
SEALER_NEST = Coordinate(442.2, 21.5, 114.0)

# Bio-Rad CFX Opus 96: 330 W x 560 D x 360 H mm, 22 kg (Instrument Guide 10000119983). Turned so its
# front faces the robot (+x), so here 560 along x. Stands left of the chassis on a shelf 100 mm
# below the bench (Sirio: the two may stand on different height planes, lined up in x and y).
QPCR_SIZE = (560.0, 330.0, 360.0)
QPCR_LOCATION = Coordinate(-676.215, 92.2, -180.5)        # deck frame: x -560..0, z -100..260 from the robot
# ESTIMATE: the block, lid retracted, 90 mm behind the front face and 40 mm under the top; plate
# centre 90 mm left of the chassis, 7 mm inside the arm's leftmost reach facing left.
QPCR_NEST = Coordinate(406.1, 122.3, 320.0)

# Where the robot stands in the room the 3D view draws: far enough in that the qPCR machine on its
# left stays inside the room. Everything else is placed relative to the deck.
STAR_AT = Coordinate(700.0, 300.0, 0.0)

TIP_RAIL = 20      # the tips moved right, freeing the deck's back-left for the sealer
HOME_SITE = 2      # site 0 is too far forward for a gripper facing left (elbow y < 178.6)
# Levels 2-3 (plan 12): the unknown samples, in 1.5 mL Eppendorf tubes on a Hamilton SMP_CAR_32_A00
# sample carrier (cat. 173410, inserts 187350; PyLabRobot's caliper-checked definition), one track
# wide, right of the tips. Tubes in the carrier's front positions, one per sample.
SAMPLE_RAIL = 26
SAMPLE_TUBES = ("S1", "S2", "S3", "S4", "S5", "S6")


@dataclass
class Workcell:
    facility: Facility
    star: STARDevice
    lh: LiquidHandler
    deck: HamiltonSTARDeck
    plate: Plate
    tips: TipRack
    troughs: dict[str, Trough]
    sealer: Sealer
    sealer_dock: ResourceHolder
    cycler: Thermocycler
    home: PlateHolder
    sample_tubes: dict[str, Tube]


async def build_workcell() -> Workcell:
    """Build the whole workcell, set every machine up, and hand it back."""
    set_volume_tracking(True)

    # The order matters: see the module docstring.
    deck = STARLetDeck(name="deck")
    lh = LiquidHandler(backend=LiquidHandlerChatterboxBackend(num_channels=8), deck=deck)
    # The left side open (no extension housing, no side panel): the arm reaches out to the qPCR.
    star = STARlet(simulation=True, deck=deck, extension_housing=False)

    tip_carrier = hamilton_tip_carrier_L5(name="tip_carrier")
    tips = hamilton_96_tiprack_300uL_filter(name="tips")
    tip_carrier[0] = tips
    deck.assign_child_resource(tip_carrier, track=TIP_RAIL)

    # Six troughs, and one carrier holds four: hence two carriers.
    troughs: dict[str, Trough] = {}
    trough_carrier = Trough_CAR_4R200_A00(name="trough_carrier")
    for site, name in enumerate(["mastermix", "mg", "primers_clean", "primers_dimer"]):
        troughs[name] = hamilton_1_trough_200mL_Vb(name=name)
        trough_carrier[site] = troughs[name]
    deck.assign_child_resource(trough_carrier, track=7)
    trough_carrier_2 = Trough_CAR_4R200_A00(name="trough_carrier_2")
    for site, name in enumerate(["template", "water"]):
        troughs[name] = hamilton_1_trough_200mL_Vb(name=name)
        trough_carrier_2[site] = troughs[name]
    deck.assign_child_resource(trough_carrier_2, track=10)

    plate_carrier = hamilton_plate_carrier_L5_ac(name="plate_carrier")
    plate = biorad_96_wellplate_200uL_Vb(name="pcr_plate")
    plate_carrier[HOME_SITE] = plate
    deck.assign_child_resource(plate_carrier, track=13)
    home = plate.parent  # the carrier's site (plate_carrier-0), not the carrier

    sample_carrier = hamilton_tube_carrier_32_a00_insert_eppendorf_1_5mL(name="sample_carrier")
    sample_tubes: dict[str, Tube] = {}
    for site, name in enumerate(SAMPLE_TUBES):
        sample_tubes[name] = eppendorf_tube_1500uL_Vb(name=f"sample_{name}")
        sample_carrier[site] = sample_tubes[name]
    deck.assign_child_resource(sample_carrier, track=SAMPLE_RAIL)

    # Both are deck children, even where they overhang or stand off it: `lh.move_plate` only
    # files a plate under the deck.
    sealer = Sealer(backend=SimulatedSealerBackend())
    sealer_dock = ResourceHolder(name="sealer_dock", size_x=SEALER_SIZE[0], size_y=SEALER_SIZE[1],
                                 size_z=SEALER_SIZE[2], child_location=SEALER_NEST,
                                 model="Hamilton Plate Sealer 93005-01")
    deck.assign_child_resource(sealer_dock, location=SEALER_LOCATION, ignore_collision=True)
    # A mock: the 8 zones are the 8 rows of the CFX Opus's gradient; results come from the truth model.
    cycler = Thermocycler(
        name="qpcr", size_x=QPCR_SIZE[0], size_y=QPCR_SIZE[1], size_z=QPCR_SIZE[2],
        backend=ThermocyclerChatterboxBackend(name="qpcr_backend", num_zones=8),
        child_location=QPCR_NEST, model="Bio-Rad CFX Opus 96")
    deck.assign_child_resource(cycler, location=QPCR_LOCATION, ignore_collision=True)

    facility = Facility(name="facility", size_x=2600, size_y=1400, size_z=1000)
    facility.assign_child_resource(star, location=STAR_AT)

    await star.setup()
    await lh.setup()
    await cycler.setup()
    await sealer.setup()

    return Workcell(facility=facility, star=star, lh=lh, deck=deck, plate=plate, tips=tips,
                    troughs=troughs, sealer=sealer, sealer_dock=sealer_dock, cycler=cycler,
                    home=home, sample_tubes=sample_tubes)


def grip_point(holder: ResourceHolder, plate: Plate) -> Coordinate:
    """Where the finger centre must be to hold `plate` when it sits in `holder`."""
    if plate.parent is holder:
        corner = plate.get_absolute_location()
    else:
        corner = holder.get_absolute_location() + holder.child_location
    return Coordinate(corner.x + plate.get_size_x() / 2,
                      corner.y + plate.get_size_y() / 2,
                      corner.z + plate.get_size_z() - GRIP_DEPTH_MM)


async def _finger_offset(workcell: Workcell) -> Coordinate:
    """Finger centre minus elbow joint, as the arm reports it in its current pose."""
    pose = await workcell.star.iswap.request_pose()
    finger, elbow = pose.gripper_center_location, pose.elbow_joint_location
    return Coordinate(finger.x - elbow.x, finger.y - elbow.y, finger.z - elbow.z)


def _is_under(resource: Resource, ancestor: Resource) -> bool:
    node = resource
    while node is not None:
        if node is ancestor:
            return True
        node = node.parent
    return False


async def move_plate_to(workcell: Workcell, destination: ResourceHolder) -> None:
    """File the plate at `destination` at once: the bookkeeping of a plate move, no arm motion.

    The arm's own route, paced and drawn, is the twin's `src.twin.motion.carry_plate`. Refuses a
    destination outside the deck's subtree, as the liquid handler does.
    """
    if not _is_under(destination, workcell.deck):
        raise ValueError(f"Resources '{destination.name}' is not in the subtree of 'deck'. "
                         "This operation is not currently supported.")
    # Gripped from the left, as the twin's arm does (`src.twin.motion.FACING`).
    await workcell.lh.move_plate(workcell.plate, destination, pickup_direction=GripDirection.LEFT,
                                 drop_direction=GripDirection.LEFT,
                                 pickup_distance_from_top=GRIP_DEPTH_MM)


if __name__ == "__main__":
    import logging

    from src.lab.viewer import start_viewer, stop_viewer

    async def _demo() -> None:
        logging.disable(logging.WARNING)
        wc = await build_workcell()
        viewer = await start_viewer(wc, open_browser=True)
        try:
            print("viewer is up; the first move starts in 10 s")
            await asyncio.sleep(10)  # time to find the plate before anything moves
            for stop in (wc.sealer_dock, wc.cycler, wc.home):
                await move_plate_to(wc, stop)
                print(f"plate is on {wc.plate.parent.name}")
                await asyncio.sleep(8)
            print("done; Ctrl+C to close the viewer")
            await asyncio.Event().wait()
        finally:
            await stop_viewer(viewer)

    try:
        asyncio.run(_demo())
    except KeyboardInterrupt:
        pass
