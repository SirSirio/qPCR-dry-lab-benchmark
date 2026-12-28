"""The small commands of the robot in words: "Draw 5 uL from strip 3", "Lift slowly (5 mm/s)". The place is the one that is really under the tips."""

HIGH = 2            # mm: a tip that ends so far above a tube is over it, not in it


class Words:
    """`thing`: name of a tube or a well on the deck -> what people call it, for example "strip 3"."""

    def __init__(self, world, thing):
        self.world, self.thing = world, thing
        self.goal = lambda: ""              # what the program calls the place that it goes to, if it says so

    def _at(self, machine, mount: str, goal=None) -> tuple[list[str], bool]:
        """What the tips stand in, or over; and whether they are in it."""
        pipette = machine.pipettes[mount]
        x, y, z = goal or machine.end(mount)
        back = y + 9.0 * pipette.nozzle
        names, inside = [], False
        for k in sorted(pipette.tips) or [pipette.nozzle]:
            if place := self.world.below(x, back - 9.0 * k):
                names.append(self.thing(place.resource.name))
                inside |= z <= place.top + HIGH
        return list(dict.fromkeys(names)), inside

    def move(self, machine, mount: str, goal, slowly: float | None) -> str:
        names, inside = self._at(machine, mount, goal)
        now = machine.end(mount)
        how = f" slowly ({slowly:g} mm/s)" if slowly else ""
        if abs(goal[0] - now[0]) + abs(goal[1] - now[1]) < 0.01:
            return f"Lift{how}" if goal[2] > now[2] else f"Go down{how}"
        if goal_name := self.goal():
            return f"Go to {goal_name}{how}"
        if not names:
            return f"Go to a free place in the air{how}"
        return f"Go {'to' if inside else 'over'} {' and '.join(names)}{how}"

    def take(self, machine, mount: str, goal) -> str:
        spots = [spot for k in range(machine.pipettes[mount].channels)
                 if (spot := self.world.tip_at(goal[0], goal[1] + 9.0 * (machine.pipettes[mount].nozzle - k), goal[2] - 1, 2))]
        if not spots:
            return "Go to the tips"
        slot = self.world.deck.get_slot(spots[0].parent)
        column = spots[0].get_identifier()[1:]
        rows = "" if len(spots) == 8 else f", row{'s' * (len(spots) > 1)} {spots[0].get_identifier()[0]}" + f" to {spots[-1].get_identifier()[0]}" * (len(spots) > 1)
        return f"Take {len(spots)} tip{'s' * (len(spots) != 1)} from slot {slot}, column {column}{rows}"

    def draw(self, machine, mount: str, volume: float) -> str:
        names, inside = self._at(machine, mount)
        return f"Draw {volume:.3g} \u00b5L from {' and '.join(names)}" if names and inside else f"Draw {volume:.3g} \u00b5L of air"

    def give(self, machine, mount: str, volume: float, flow: float) -> str:
        names, inside = self._at(machine, mount)
        slowly = " slowly" if flow < 3 else ""
        return f"Give {volume:.3g} \u00b5L{slowly} into {' and '.join(names)}" if names and inside else f"Give {volume:.3g} \u00b5L{slowly} into the air"
