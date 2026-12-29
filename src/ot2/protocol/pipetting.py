"""The words that the original says to its pipette `p20m`, for PyLabRobot's 8-channel pipette.

Taking and throwing away tips are PyLabRobot's own calls. Its `aspirate` and `dispense` do not fit here: after each of them the pipette goes up
at once, at full speed. That would pull the tip out of the gel before the slow lift, and the mixing would leave the tube between two strokes. So
the way and the stroke of the plunger are two steps here, as in the original, made of the commands that PyLabRobot itself uses inside
(`move_to`, `aspirate_in_place`, `dispense_in_place` of its `OpentronsRun`). Only this file touches such inner parts.
"""

from pylabrobot.opentrons import OT2_8ChannelPipette
from pylabrobot.opentrons.tracking import track_liquid_transfer
from pylabrobot.resources import Coordinate, TipSpot

from .choices import ROUNDING, TIP_HOLDS
from .places import PITCH, Place

FLOW_RATE = 7.6                 # µL/s, the normal speed of the plunger of a P20 8-channel
TIP_OVERLAP = 8.25              # mm that a nozzle goes into its tip, Opentrons' number for this pipette
TRASH_SIDE = 16.055             # mm. The tips fall to the right and to the left of the middle in turn, so they do not pile up
TRASH_DOWN = -10                # mm. PyLabRobot lets tips fall 10 mm above the trash, the original at its upper edge
OPEN_TUBES = "eppendorf"        # so the names of the places begin at which empty nozzles may come lower than what stands around


class Pipetting:
    def __init__(self, pipette: OT2_8ChannelPipette):
        self.pipette = pipette
        self.in_tips = 0.0                      # µL in each tip, liquid and air
        self._liquid = 0.0                      # µL, how much of it is liquid. It hangs below the air, so it leaves the tip first
        self._place: Place | None = None        # where the tips are; None: not at one of our places
        self._nozzle = 1                        # the one with the back tip. 1 is the back one of the 8
        self._tips_thrown = 0

    async def pick_up_tip(self, spots: list[TipSpot], nozzle: int = 1) -> None:
        """Up to 8 tips of one column, the back one first. They sit on the back nozzles; the others reach over empty spots or beyond the rack.

        With another `nozzle`: one single tip on that one. So it reaches places near the front, where the back nozzle does not come.
        """
        if nozzle == 1:
            await self.pipette.pick_up_tips(spots)
        else:
            await self._pick_up_in_the_middle(spots, nozzle)
        self.in_tips, self._liquid, self._place, self._nozzle = 0.0, 0.0, None, nozzle

    def check_pick_up(self, spots: list[TipSpot], nozzle: int = 1) -> None:
        """Asks PyLabRobot, and nothing moves. ValueError if another nozzle would take a tip, too, or hit something, or if the place is out of reach."""
        self.pipette._check_tip_pickup(spots, spots[0].tip_for_pickup(), Coordinate.zero(), range(nozzle - 1, nozzle - 1 + len(spots)))

    async def _pick_up_in_the_middle(self, spots: list[TipSpot], nozzle: int) -> None:
        """PyLabRobot takes tips only with nozzles at one end of the pipette, because the robot itself knows no other choice. But the robot always goes where
        the back nozzle is sent: 9 mm further back for each nozzle, and another one meets the tip. The checks and the books are PyLabRobot's own."""
        [spot], pipette, rack = spots, self.pipette, spots[0].parent
        async with self._alone():
            if pipette.has_tip:
                raise RuntimeError("There is a tip on the pipette already")
            tip = spot.tip_for_pickup()
            self.check_pick_up(spots, nozzle)
            await pipette.robot._load_tip_rack(rack, tip)
            labware = pipette.robot._require_labware().get(rack).labware_id
            await pipette._run.pick_up_tip(pipette.pipette_id, labware, rack.get_child_identifier(spot), behind(nozzle) + Coordinate(z=tip.get_size_z()))
            spot.unassign_tip()
            pipette._tips, pipette._tip_origins, pipette._tip_channels = (tip,), (spot,), (nozzle - 1,)
            await pipette._retract_to_traversal_height()

    async def drop_tip(self) -> None:
        """Into the trash, with what is still in them."""
        side = TRASH_SIDE if self._tips_thrown % 2 == 0 else -TRASH_SIDE
        if self._nozzle != 1:                   # or PyLabRobot would put back a choice of nozzles that the robot never got
            self.pipette._tip_channels = (0,)
        await self.pipette.discard_tips(offset=Coordinate(x=side, z=TRASH_DOWN), allow_nonzero_volume=True)
        self._tips_thrown += 1
        self.in_tips, self._liquid, self._place, self._nozzle = 0.0, 0.0, None, 1

    async def move_to(self, place: Place, speed: float | None = None, force_direct: bool = False) -> None:
        """Up, over, and down to the place. With `force_direct` straight there: only inside one well. `speed` in mm/s."""
        async with self._alone():
            if place.wells and len(place.wells) != len(self.pipette.tips):
                raise ValueError(f"{place.name} has {len(place.wells)} wells for {len(self.pipette.tips)} tips")
            self._check_empty_nozzles(place)
            self.pipette._validate_position(place.point)        # PyLabRobot counts with the nozzle that has the tip, the robot with the back one
            await self.pipette._run.move_to(self.pipette.pipette_id, place.point + behind(self._nozzle), speed=speed, minimum_z_height=None,
                                            force_direct=force_direct)
            self._place = place

    async def aspirate(self, volume: float, place: Place, force_direct: bool = False) -> None:
        """Goes to `place`, if the tips are not there, and draws `volume` µL into each. They stay there."""
        async with self._alone():
            await self._go_there(place, force_direct)
            if self.in_tips + volume > TIP_HOLDS + ROUNDING:
                raise RuntimeError(f"Cannot aspirate {volume:g} µL at {place.name}: {self.in_tips:g} of {TIP_HOLDS:g} µL are in the tip already")
            liquid = volume if place.wells else 0
            with track_liquid_transfer(self._trackers(place.wells), self._trackers(self.pipette.tips), liquid):
                await self.pipette._run.aspirate_in_place(self.pipette.pipette_id, volume, FLOW_RATE)
            self.in_tips += volume
            self._liquid += liquid

    async def dispense(self, volume: float, place: Place, flow_rate: float = FLOW_RATE) -> None:
        """Goes to `place`, if the tips are not there, and gives `volume` µL from each. They stay there. `flow_rate` in µL/s."""
        async with self._alone():
            await self._go_there(place)
            if volume > self.in_tips + ROUNDING:
                raise RuntimeError(f"Cannot dispense {volume:g} µL at {place.name}: only {self.in_tips:g} µL are in the tip")
            liquid = min(volume, self._liquid)
            with track_liquid_transfer(self._trackers(self.pipette.tips), self._trackers(place.wells), liquid):
                await self.pipette._run.dispense_in_place(self.pipette.pipette_id, volume, flow_rate)
            self.in_tips -= volume
            self._liquid -= liquid

    async def _go_there(self, place: Place, force_direct: bool = False) -> None:
        if self._place is None or place.point != self._place.point:
            await self.move_to(place, force_direct=force_direct)

    def _alone(self):
        """PyLabRobot's lock. As long as it is held, `robot.home()` or `robot.stop()` from another task waits, so nothing comes between the way
        and the stroke."""
        self.pipette._require_active()
        return self.pipette.robot._operation_lock

    def _trackers(self, things) -> list:
        """PyLabRobot's bookkeeping, one for each tip: how much is in a well or in a tip. Nobody keeps books of the air."""
        return [thing.tracker for thing in things] or [None] * len(self.pipette.tips)

    def _check_empty_nozzles(self, place: Place) -> None:
        """With fewer than 8 tips the other nozzles hang in front (or also behind), about 31 mm higher than the end of a tip. PyLabRobot checks whether
        they would hit something there.

        Not at the Eppendorf tubes: there the empty nozzles come lower than the rims of the next tubes. The original goes to the same place, but this
        check would refuse it. And PyLabRobot sees the nozzles 5 mm too high, so we tell it a lower place.
        """
        if place.name.startswith(OPEN_TUBES):
            return
        tip = self.pipette.tips[0]
        end = place.point + self.pipette.robot.deck.slot_locations[0] - Coordinate(z=TIP_OVERLAP - tip.fitting_depth)
        self.pipette._check_empty_nozzles(end, tip, self.pipette.tip_channels, f"going to {place.name}")


def behind(nozzle: int) -> Coordinate:
    """From a nozzle to the back one, number 1."""
    return Coordinate(y=(nozzle - 1) * PITCH)
