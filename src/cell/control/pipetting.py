"""The deck of the pipetting robot, and PyLabRobot's print-only robot made quiet.

What an experiment finds on the deck, by name, with `robot.deck.get_resource(NAME)`:

    "tips1" to "tips5"      racks of 96 tips, 300 uL, with filter
    "trough"                one trough of 60 mL, wide enough for all 8 channels
    "P1", "N1", ...         the plates the robot has taken in, flat 96-well plates

PyLabRobot counts neither tips nor liquids unless the experiment switches that on (`set_tip_tracking`,
`set_volume_tracking`). So here the racks never run empty, and nobody claims to know what is in a well.
"""

import asyncio

from pylabrobot.legacy.liquid_handling import LiquidHandler
from pylabrobot.legacy.liquid_handling.backends import LiquidHandlerChatterboxBackend
from pylabrobot.resources.corning import cor_96_wellplate_360uL_Fb
from pylabrobot.resources.hamilton import (STARLetDeck, Trough_CAR_5R60_A00, hamilton_1_trough_60mL_Vb,
                                           hamilton_96_tiprack_300uL_filter, hamilton_plate_carrier_L5_ac,
                                           hamilton_tip_carrier_L5)

from .messages import quietly

COMMANDS_PER_PLATE = 48     # 96 wells with 8 channels are 12 rounds of: tips on, aspirate, dispense, tips off


class QuietRobot(LiquidHandlerChatterboxBackend):
    """What the original prints goes to `tell`, line by line. `commands` counts what the 8 channels did."""

    def __init__(self, tell):
        super().__init__(num_channels=8)
        self._head96_installed = False      # our STARlet has no 96 head
        self._tell, self.commands = tell, 0

    async def setup(self):
        await quietly(super().setup(), self._tell)

    async def stop(self):
        await quietly(super().stop(), self._tell)

    async def pick_up_tips(self, ops, use_channels, **more):
        await self._command(super().pick_up_tips(ops, use_channels, **more))

    async def drop_tips(self, ops, use_channels, **more):
        await self._command(super().drop_tips(ops, use_channels, **more))

    async def aspirate(self, ops, use_channels, **more):
        await self._command(super().aspirate(ops, use_channels, **more))

    async def dispense(self, ops, use_channels, **more):
        await self._command(super().dispense(ops, use_channels, **more))

    async def pick_up_resource(self, pickup):
        raise NotImplementedError("the steps of `pipette` cannot move plates; use take_in and put_out before or after it")

    async def _command(self, printing) -> None:
        self.commands += 1
        await quietly(printing, self._tell)
        await asyncio.sleep(0)      # a whole plate is a third of a second of computing: let the other tasks run, too


def carriers(prefix: str = "") -> list[tuple]:
    """What stands on the deck, and where: carrier and track. The order is our choice. `prefix`: for the names in a second deck."""
    tips, troughs = hamilton_tip_carrier_L5(f"{prefix}tips"), Trough_CAR_5R60_A00(f"{prefix}troughs")
    for k in range(5):
        tips[k] = hamilton_96_tiprack_300uL_filter(f"{prefix}tips{k + 1}")
    troughs[0] = hamilton_1_trough_60mL_Vb(f"{prefix}trough")
    return [(tips, 1), (hamilton_plate_carrier_L5_ac(f"{prefix}plates"), 8), (troughs, 15)]


class Pipetting:
    def __init__(self, tell):
        self._backend = QuietRobot(tell)
        self._plates = {}           # plates keep their PyLabRobot object, with all that an experiment noted in it
        deck = STARLetDeck()
        for carrier, track in carriers():
            deck.assign_child_resource(carrier, track=track)
        self._carrier = deck.get_resource("plates")
        self._robot = LiquidHandler(backend=self._backend, deck=deck)

    async def run(self, steps, plates: list[str | None]) -> int:
        """Run the steps with these plates on the five places of the deck. Returns the number of commands."""
        if not self._robot.setup_finished:
            await self._robot.setup()
        for site in self._carrier.sites.values():
            if site.resource is not None:
                site.resource.unassign()
        for k, name in enumerate(plates):
            if name is not None:
                if name not in self._plates:
                    self._plates[name] = cor_96_wellplate_360uL_Fb(name)
                self._carrier[k] = self._plates[name]
        self._backend.commands = 0
        await steps(self._robot)
        return self._backend.commands
