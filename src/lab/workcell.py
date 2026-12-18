"""The simulated workcell: a Hamilton STARlet with its deck, labware and docked instruments.

This is the only module in the project that knows PyLabRobot's import paths for resources and
devices. Everything else receives a `Workcell` and works through its fields.

Measured facts this module relies on (see docs/RESEARCH-NOTES.md):
- Construction order is load-bearing: deck -> LiquidHandler -> STARlet. The LiquidHandler takes
  the deck as its child, and the STARlet takes it back; `lh.deck` keeps working either way.
- `lh.move_plate` refuses any destination outside the deck's subtree, so the sealer dock and the
  cycler are children of the deck.
- The chatterbox backend never drives the iSWAP, so the arm is moved here, by its own commands.
- Those commands place the elbow. The fingers sit at a fixed offset from it, read from the arm.
"""

import asyncio
from dataclasses import dataclass

from pylabrobot.hamilton.star.device import STARlet, STARDevice
from pylabrobot.legacy.liquid_handling import LiquidHandler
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
)
from pylabrobot.resources.hamilton.hamilton_decks import HamiltonSTARDeck
from pylabrobot.resources.biorad import biorad_96_wellplate_200uL_Vb
from pylabrobot.resources.plate import Plate
from pylabrobot.resources.resource import Resource
from pylabrobot.resources.resource_holder import ResourceHolder
from pylabrobot.resources.tip_rack import TipRack
from pylabrobot.resources.trough import Trough
from pylabrobot.visualizer3D.facility import Facility

from src.lab.instruments import SimulatedSealerBackend

# How far below the plate's top edge the fingers close, in mm.
GRIP_DEPTH_MM = 5.0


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


async def build_workcell() -> Workcell:
    """Build the whole workcell, set every machine up, and hand it back."""
    set_volume_tracking(True)

    # The order matters: see the module docstring.
    deck = STARLetDeck(name="deck")
    lh = LiquidHandler(backend=LiquidHandlerChatterboxBackend(num_channels=8), deck=deck)
    star = STARlet(simulation=True, deck=deck)

    tip_carrier = hamilton_tip_carrier_L5(name="tip_carrier")
    tips = hamilton_96_tiprack_300uL_filter(name="tips")
    tip_carrier[0] = tips
    deck.assign_child_resource(tip_carrier, track=1)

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
    plate_carrier[0] = plate
    deck.assign_child_resource(plate_carrier, track=13)
    home = plate.parent  # the carrier's site (plate_carrier-0), not the carrier

    # Both docks sit on rail 19, inside the iSWAP's reach; the cycler behind the sealer.
    sealer = Sealer(backend=SimulatedSealerBackend())
    sealer_dock = ResourceHolder(name="sealer_dock", size_x=150, size_y=110, size_z=180,
                                 child_location=Coordinate(11, 12, 90))
    deck.assign_child_resource(sealer_dock, location=Coordinate(505, 50, 0),
                               ignore_collision=True)
    cycler = Thermocycler(
        name="qpcr", size_x=150, size_y=120, size_z=200,
        backend=ThermocyclerChatterboxBackend(name="qpcr_backend", num_zones=8),
        child_location=Coordinate(10, 10, 100))
    deck.assign_child_resource(cycler, location=Coordinate(505, 170, 0), ignore_collision=True)

    facility = Facility(name="facility", size_x=2600, size_y=1400, size_z=1000)
    facility.assign_child_resource(star, location=Coordinate(0, 0, 0))

    await star.setup()
    await lh.setup()
    await cycler.setup()
    await sealer.setup()

    return Workcell(facility=facility, star=star, lh=lh, deck=deck, plate=plate, tips=tips,
                    troughs=troughs, sealer=sealer, sealer_dock=sealer_dock, cycler=cycler,
                    home=home)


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


async def aim_gripper_at(workcell: Workcell, point: Coordinate) -> None:
    """Face the arm front and put the finger centre (not the elbow) over `point`, at safe height."""
    iswap = workcell.star.iswap
    await iswap.make_space()
    await iswap.elbow_move_to_safe_z_height()
    # Rotate first: the finger offset depends on the angles.
    await iswap.rotate_to_angles(elbow_absolute_angle="front", gripper_absolute_angle="front")
    off = await _finger_offset(workcell)
    await iswap.elbow_move_to_x_position(point.x - off.x)
    await iswap.elbow_move_to_y_position(point.y - off.y)


async def _lower_fingers_to(workcell: Workcell, z: float) -> None:
    off = await _finger_offset(workcell)
    await workcell.star.iswap.elbow_move_to_z_position(z - off.z)


def _is_under(resource: Resource, ancestor: Resource) -> bool:
    node = resource
    while node is not None:
        if node is ancestor:
            return True
        node = node.parent
    return False


async def move_plate_to(workcell: Workcell, destination: ResourceHolder) -> None:
    """Carry the plate to `destination` with the iSWAP, then record the move.

    Refuses a destination outside the deck's subtree before the arm moves.
    """
    plate = workcell.plate
    if not _is_under(destination, workcell.deck):
        raise ValueError(f"Resources '{destination.name}' is not in the subtree of 'deck'. "
                         "This operation is not currently supported.")

    iswap = workcell.star.iswap
    if iswap is None:
        await workcell.lh.move_plate(plate, destination)
        return

    # Pick.
    source = grip_point(plate.parent, plate)
    await aim_gripper_at(workcell, source)
    await iswap.gripper_open()
    await _lower_fingers_to(workcell, source.z)
    await iswap.gripper_close_with_force_sensed_width_window(width=plate.get_size_y())
    await iswap.elbow_move_to_safe_z_height()

    # Carry and place.
    target = grip_point(destination, plate)
    await aim_gripper_at(workcell, target)
    await _lower_fingers_to(workcell, target.z)
    await iswap.gripper_open()
    await iswap.elbow_move_to_safe_z_height()

    # Bookkeeping: the plate changes parent at the moment of release.
    await workcell.lh.move_plate(plate, destination)
    await iswap.park()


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
