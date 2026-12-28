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
from .places import Place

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
        self._tips_thrown = 0

    async def pick_up_tip(self, spots: list[TipSpot]) -> None:
        """1, 4 or 8 tips of one column, the back one first. They sit on the back nozzles; the others reach over empty spots or beyond the rack."""
        await self.pipette.pick_up_tips(spots)
        self.in_tips, self._liquid, self._place = 0.0, 0.0, None

    async def drop_tip(self) -> None:
        """Into the trash, with what is still in them."""
        side = TRASH_SIDE if self._tips_thrown % 2 == 0 else -TRASH_SIDE
        await self.pipette.discard_tips(offset=Coordinate(x=side, z=TRASH_DOWN), allow_nonzero_volume=True)
        self._tips_thrown += 1
        self.in_tips, self._liquid, self._place = 0.0, 0.0, None

    async def move_to(self, place: Place, speed: float | None = None, force_direct: bool = False) -> None:
        """Up, over, and down to the place. With `force_direct` straight there: only inside one well. `speed` in mm/s."""
        async with self._alone():
            if place.wells and len(place.wells) != len(self.pipette.tips):
                raise ValueError(f"{place.name} has {len(place.wells)} wells for {len(self.pipette.tips)} tips")
            self._check_empty_nozzles(place)
            await self.pipette._move_to(place.point, speed=speed, force_direct=force_direct)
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
        """With fewer than 8 tips the other nozzles hang in front, about 31 mm higher than the end of a tip. PyLabRobot checks whether they would
        hit something there.

        Not at the Eppendorf tubes: there the empty nozzles come lower than the rims of the next tubes. The original goes to the same place, but this
        check would refuse it. And PyLabRobot sees the nozzles 5 mm too high, so we tell it a lower place.
        """
        if place.name.startswith(OPEN_TUBES):
            return
        tip = self.pipette.tips[0]
        end = place.point + self.pipette.robot.deck.slot_locations[0] - Coordinate(z=TIP_OVERLAP - tip.fitting_depth)
        self.pipette._check_empty_nozzles(end, tip, self.pipette.tip_channels, f"going to {place.name}")
