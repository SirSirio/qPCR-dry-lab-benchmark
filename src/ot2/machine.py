"""What an OT-2 does when it gets a command: the ways of the gantry, the plunger, the ejector, and what follows for tips and liquids.

    machine = Machine(world, clock)
    await machine.home()
    await machine.go("left", (x, y, z))             # the lower end of the tip, or of the nozzle, that the robot counts with
    await machine.press("left")                     # down into the tips that stand there
    await machine.draw("left", 5, 7.6)              # uL, uL/s

Everything takes the time that it takes on the real robot (speeds.py), and `clock` shows the way in small steps. It knows no labware and no
names from the program: what stands under a nozzle is looked up in the world.

A move is looked at before it begins (`watch`, see clearance.py). `say` gets each small command in words.
"""

from dataclasses import dataclass, field

from pylabrobot.resources import Coordinate, Tip

from . import speeds
from .beliefs import Beliefs, tips
from .liquids import AIR
from .speeds import Straight

PITCH = 9.0             # mm between two nozzles, from the back to the front
FALL_LEAST = 0.05       # s
NOTICED = 0.05          # uL of air instead of liquid: less is not worth a word
SPILL = 0.5             # uL that stand over the rim before they run over. Estimate


class Refused(RuntimeError):
    """What the real robot refuses. `kind` is Opentrons' name of the error."""

    def __init__(self, kind: str, text: str):
        super().__init__(text)
        self.kind = kind


@dataclass
class Pipette:
    mount: str
    name: str
    channels: int = 8
    z: float = 0.0                              # the lower end of its nozzles above the deck
    tips: dict[int, Tip] = field(default_factory=dict)      # nozzle, 0 at the back -> tip
    tip_length: float = 0.0                     # so far the robot believes the end of a tip to be below the nozzle; 0 without tips
    front: bool = False                         # it counts with its front nozzle, for tips on the front ones only
    ready: bool = False                         # the plunger stands at its lower stop, or holds what was drawn. Else it cannot draw
    plunger: float = speeds.PLUNGER_TOP

    @property
    def nozzle(self) -> int:
        return self.channels - 1 if self.front else 0


class Machine:
    def __init__(self, world, clock, pipettes: dict[str, str], beliefs: Beliefs, watch=None):
        """`pipettes`: mount -> name, those that the program can use. `beliefs`: what the program thinks is under the tips."""
        self.beliefs = beliefs
        self.world, self.clock, self.model, self.watch = world, clock, world.model, watch
        self.pipettes = {mount: Pipette(mount, name) for mount, name in pipettes.items()}
        self.homed = False
        self.top = {mount: self.model.reach(mount)["z"][1] for mount in pipettes}       # the end of the nozzles at home, from the maker's manual
        self.bottom = {mount: self.model.reach(mount)["z"][0] for mount in pipettes}
        self.busy_with = None                   # what `say` said last
        self.say = lambda text: None
        self.remark = lambda text: None         # something went another way than the program believes
        self.vessels_changed = lambda: None     # for the picture of the liquids
        # The back nozzle of the first pipette. Switched off, it stands anywhere: here near its home, so that it hides nothing on the deck
        self.x, self.y = (most - 40 for most in self.model_home())
        for pipette in self.pipettes.values():
            pipette.z = self.top[pipette.mount] - 30
        self._show()

    # ---- the picture

    def _show(self) -> None:
        self.model.set_gantry(self.x, self.y)
        for pipette in self.pipettes.values():
            self.model.set_mount_z(pipette.mount, pipette.z)

    def _show_plunger(self, pipette: Pipette) -> None:
        """0 is up, 1 is the lower stop. Under the stop the plunger pushes the ejector."""
        way = speeds.PLUNGER_TOP - speeds.PLUNGER_BOTTOM
        self.model.set_plunger(pipette.mount, min(max((speeds.PLUNGER_TOP - pipette.plunger) / way, 0), 1))
        push = (speeds.PLUNGER_BLOWOUT - pipette.plunger) / (speeds.PLUNGER_BLOWOUT - speeds.PLUNGER_DROP)
        self.model.set_ejector(pipette.mount, min(max(push, 0), 1))

    # ---- places

    def end(self, mount: str) -> tuple[float, float, float]:
        """What the robot counts with: the lower end of its first tip, or of the nozzle."""
        pipette = self.pipettes[mount]
        return self.x, self.y - PITCH * pipette.nozzle, pipette.z - pipette.tip_length

    def nozzles(self, pipette: Pipette) -> list[tuple[int, float, float]]:
        return [(k, self.x, self.y - PITCH * k) for k in range(pipette.channels)]

    def highest(self, mount: str) -> float:
        """So high the end of the tip can be."""
        return self.top[mount] - speeds.RETRACT_MARGIN - self.pipettes[mount].tip_length

    # ---- commands

    async def home(self) -> None:
        self.say("Home: up, then to the right, then to the back")
        for pipette in self.pipettes.values():
            await self._to(pipette, self.x, self.y, self.top[pipette.mount], speeds.Z_HOME_SPEED, look=False)
            await self._plunger_home(pipette)
        await self.clock.work(speeds.HOME_REST)
        far_x, far_y = self.model_home()
        first = next(iter(self.pipettes.values()))
        await self._to(first, far_x, self.y, first.z, speeds.XY_HOME_SPEED, look=False)
        await self.clock.work(speeds.HOME_REST)
        await self._to(first, self.x, far_y, first.z, speeds.XY_HOME_SPEED, look=False)
        await self.clock.work(speeds.HOME_REST)
        self.homed = True

    def model_home(self) -> tuple[float, float]:
        """Where the back nozzle stands when the gantry is at its switches, to the right and at the back."""
        reach = self.model.reach()
        return reach["x"][1], reach["y"][1]

    async def go(self, mount: str, to: tuple[float, float, float], speed: float | None = None, lowest: float | None = None, direct: bool = False,
                 taking=()) -> None:
        """`lowest`: the travel height is at least so high. `direct`: in one straight line, without going up first. `taking`: the spots of the tips it
        goes to."""
        pipette = self._moves(mount)
        for x, y, z in self.way(mount, to, lowest, direct):
            await self._to(pipette, x, y + PITCH * pipette.nozzle, z + pipette.tip_length, speed, taking=taking)

    def way(self, mount: str, to, lowest: float | None = None, direct: bool = False) -> list[tuple[float, float, float]]:
        """The corners of the way, as Opentrons plans it (waypoints.py there): up to the travel height, across, down."""
        x, y, z = self.end(mount)
        if direct:
            return [to]
        most = self.highest(mount)
        if to[2] + 1 > most:
            raise Refused("FailedToPlanMoveError", f"the place is {to[2]:.0f} mm high, and this tip cannot be higher than {most:.0f} mm")
        least = max(self.highest_thing(), lowest or 0)
        if least + 1 > most:
            raise Refused("FailedToPlanMoveError", f"the way must be {least:.0f} mm high, and this tip cannot be higher than {most:.0f} mm")
        travel = max(min(most, max(least + speeds.ARC_MARGIN, to[2])), z)
        corners = [(x, y, travel)] if travel > z else []
        if travel > to[2]:
            corners.append((to[0], to[1], travel))
        return [*corners, to]

    def highest_thing(self) -> float:
        """As far as the robot knows: the trash is always there. What else it knows, the program has loaded (robot.py)."""
        return max(speeds.TRASH_TOP, *self.known_heights) if self.known_heights else speeds.TRASH_TOP

    known_heights: tuple = ()

    async def press(self, mount: str, length: float) -> None:
        """Go down into the tips under the nozzles, and up again to the very top. `length`: of the tip, as the program has told it."""
        pipette = self._moves(mount)
        if pipette.tips or pipette.tip_length:
            raise Refused("TipAttachedError", "there is a tip on the pipette already")
        await self._plunge(pipette, speeds.PLUNGER_BOTTOM, speeds.PLUNGER_HOME_SPEED)
        begin = pipette.z
        found = self.tips_under(pipette, self.x, self.y, begin)
        low = begin - (speeds.TIP_OVERLAP if found else speeds.PRESS_WAY)
        seconds = speeds.PRESS_WAY / speeds.PRESS_SPEED
        if self.watch:
            self.watch.look(self, pipette, Straight((self.x, self.y, begin), (self.x, self.y, low)), found.values())

        def down(t: float) -> None:
            pipette.z = max(begin - speeds.PRESS_SPEED * t, low)
            self.model.set_mount_z(mount, pipette.z)
        await self.clock.work(seconds, down)
        for k, spot in found.items():
            pipette.tips[k] = self._hang(pipette, k, spot)
        if not found:
            self.remark("There was no tip under the nozzles. The robot has no sensor for that, so it goes on")
        pipette.tip_length = length - speeds.TIP_OVERLAP
        pipette.ready = True
        await self._to(pipette, self.x, self.y, self.top[mount], None)       # Opentrons: `retract` after a pick-up goes to the switch

    def tips_under(self, pipette: Pipette, x: float, y: float, z: float) -> dict:
        """The tips that the nozzles go into when the back one is pressed down from here: nozzle -> spot."""
        found = {}
        for k in range(pipette.channels):
            if spot := self.world.tip_at(x, y - PITCH * k, z - speeds.TIP_OVERLAP, speeds.TIP_OVERLAP + 0.5):
                found[k] = spot
        return found

    def _hang(self, pipette: Pipette, k: int, spot) -> Tip:
        """The tip leaves its rack and hangs on the nozzle."""
        tip = spot.tip
        self.model.shaft(pipette.mount, k).mount_tip(tip)
        # PyLabRobot hangs it by the tip's own number, 3.3 mm. The robot counts with the pipette's, and so do the calibrated places of the protocol
        tip.location += Coordinate(0, 0, speeds.TIP_OVERLAP - tip.fitting_depth)
        return tip

    async def eject(self, mount: str) -> None:
        """The plunger goes down beyond its stop and pushes the tips off."""
        pipette = self._moves(mount)
        if not pipette.tip_length:
            raise Refused("TipNotAttachedError", "there is no tip on the pipette")
        await self._plunge(pipette, speeds.PLUNGER_BOTTOM, speeds.PLUNGER_HOME_SPEED)
        await self._plunge(pipette, speeds.PLUNGER_DROP, speeds.EJECT_SPEED)
        falls = []
        for k, tip in pipette.tips.items():
            if spot := self.world.empty_spot(self.x, self.y - PITCH * k):       # back into a rack
                spot.assign_tip(tip)
                continue
            falls.append((tip, *self.world.throw(tip)))
        pipette.tips, pipette.tip_length, pipette.ready = {}, 0.0, False
        self.vessels_changed()
        if falls:
            await self._fall(falls)
        await self._plunger_home(pipette)

    async def _fall(self, falls: list[tuple]) -> None:
        seconds = max(max((2 * (begin.z - end.z) / speeds.GRAVITY), 0) ** 0.5 for _, begin, end, *_ in falls) + FALL_LEAST

        def fall(t: float) -> None:
            for tip, begin, end, lean, turn in falls:
                gone = speeds.GRAVITY * t * t / 2
                whole = max(begin.z - end.z, 1e-6)
                share = min(gone / whole, 1)
                tip.location = Coordinate(begin.x + (end.x - begin.x) * share, begin.y + (end.y - begin.y) * share, begin.z - whole * share)
                tip.rotate_to(x=lean * share, y=turn * share)
        await self.clock.work(seconds, fall)

    async def draw(self, mount: str, volume: float, flow: float) -> None:
        pipette = self._liquid(mount)
        if not pipette.ready:
            raise Refused("PipetteNotReadyToAspirateError", "the plunger is not at its lower stop, so it cannot draw")
        there = self._held(pipette)
        if there + volume > speeds.MOST_VOLUME + 1e-6:
            raise Refused("InvalidAspirateVolumeError",
                          f"cannot draw {volume:g} uL: {there:g} uL are in the tip, and it holds {speeds.MOST_VOLUME:g}")
        jobs = [(tip, self._place_of(pipette, k), self._end_of(pipette, tip)) for k, tip in pipette.tips.items()]
        meant = self.beliefs.meant()
        air = {id(tip): 0.0 for tip, *_ in jobs}
        over = {id(tip): place.over_the_liquid(self._vessel(place).volume, end) for tip, place, end in jobs if place}
        if wrong := self.beliefs.wrong_place(True, [place and place.resource.name for _, place, _ in jobs]):
            self.remark(wrong)

        def part(more: float) -> None:
            for tip, place, end in jobs:
                vessel = self._vessel(place) if place else None
                liquid = min(more, place.in_reach(vessel.volume, end)) if vessel else 0.0
                mixture = vessel.take(liquid) if liquid > 0 else {}
                mixture[AIR] = mixture.get(AIR, 0) + more - liquid
                air[id(tip)] += mixture[AIR]
                self.world.of(tip).draw(mixture)
        await self._pump(pipette, volume, flow, part, +1, jobs)
        short = {tip: drawn for tip, drawn in air.items() if drawn > NOTICED}
        if meant and short:
            their, are = ("its end is", "it") if len(short) == 1 else ("their ends are", "them")
            high = [over[tip] for tip in short if tip in over]
            why = "there is not so much in it"
            if not high:
                why = f"no tube is under {are}"
            elif max(high) > 0:
                why = f"{their} {max(high):.1f} mm over the liquid"
            amount = f"{max(short.values()):.3g} \u00b5L of air instead of liquid"
            self.remark(f"{tips(len(short))} drew {amount} from {self.beliefs.called(meant)}: {why}")

    async def push(self, mount: str, volume: float, flow: float, more: float = 0, compare: bool = True) -> None:
        """`more`: uL that the plunger goes beyond, to push the last drop out. `compare`: with what the program means."""
        pipette = self._liquid(mount)
        there = self._held(pipette)
        if volume > there + 1e-6:
            raise Refused("InvalidDispenseVolumeError", f"cannot give {volume:g} uL: there are only {there:g} uL in the tip")
        jobs = [(tip, self._place_of(pipette, k), self._end_of(pipette, tip)) for k, tip in pipette.tips.items()]
        lost, meant = set(), self.beliefs.meant()
        if compare and (wrong := self.beliefs.wrong_place(False, [place and place.resource.name for _, place, _ in jobs])):
            self.remark(wrong)

        def part(less: float) -> None:
            for tip, place, _ in jobs:
                for mixture in self.world.of(tip).push(less):
                    if place:
                        self._vessel(place).add(mixture)
                    elif sum(volume for liquid, volume in mixture.items() if liquid != AIR) > 0:
                        lost.add(tip.name)
        await self._pump(pipette, volume, flow, part, -1, jobs)
        if lost:
            into = f"The program gives into {self.beliefs.called(meant)}, but there" if meant else "There"
            self.remark(f"{into} is no tube and no well under the tips: the liquid of {tips(len(lost))} is lost")
        full = [(place, self._vessel(place).volume) for _, place, _ in jobs if place and self._vessel(place).volume > place.holds_most + SPILL]
        if full:
            place, volume = max(full, key=lambda one: one[1])
            well = f"A well of {self.beliefs.called([place.resource.name])} holds {place.holds_most:.0f} \u00b5L"
            self.remark(f"{well} and has got {volume:.3g} \u00b5L: the rest runs over the {'gel' if place.is_slot else 'rim'}")
        if more:
            await self._plunge(pipette, pipette.plunger - more / speeds.UL_PER_MM, flow / speeds.UL_PER_MM)
            pipette.ready = False

    async def blow_out(self, mount: str, flow: float) -> None:
        pipette = self._liquid(mount)
        if there := self._held(pipette):
            await self.push(mount, there, flow, compare=False)
        await self._plunge(pipette, speeds.PLUNGER_BLOWOUT, flow / speeds.UL_PER_MM)
        pipette.ready = False

    async def make_ready(self, mount: str) -> None:
        """The plunger goes to its lower stop. In a liquid it would draw some; the real robot says so in its manual."""
        pipette = self._liquid(mount)
        if not pipette.ready:
            await self._plunge(pipette, speeds.PLUNGER_BOTTOM, speeds.PLUNGER_HOME_SPEED)
            pipette.ready = True

    # ---- helpers

    def _moves(self, mount: str) -> Pipette:
        if not self.homed:
            raise Refused("MustHomeError", "the robot does not know where it is: it must home first")
        return self.pipettes[mount]

    def _liquid(self, mount: str) -> Pipette:
        pipette = self._moves(mount)
        if not pipette.tip_length:
            raise Refused("TipNotAttachedError", "there is no tip on the pipette")
        return pipette

    def _held(self, pipette: Pipette) -> float:
        """uL of liquid and air, the same in all tips: there is one plunger motor."""
        return max((pipette.plunger - speeds.PLUNGER_BOTTOM) * speeds.UL_PER_MM, 0)

    @staticmethod
    def _end_of(pipette: Pipette, tip: Tip) -> float:
        return pipette.z + speeds.TIP_OVERLAP - tip.get_size_z()

    def _place_of(self, pipette: Pipette, k: int):
        return self.world.under(self.x, self.y - PITCH * k, self._end_of(pipette, pipette.tips[k]))

    def _vessel(self, place):
        return self.world.vessels[place.resource.name]

    async def _pump(self, pipette: Pipette, volume: float, flow: float, part, sign: int, jobs: list) -> None:
        begin, done = pipette.plunger, [0.0]

        def show(t: float) -> None:
            gone = min(flow * t, volume)
            part(gone - done[0])
            done[0] = gone
            pipette.plunger = begin + sign * gone / speeds.UL_PER_MM
            self._show_plunger(pipette)
            self.vessels_changed()
        await self.clock.work(volume / flow, show, quick=True)
        part(volume - done[0])
        for tip, place, _ in jobs:
            tip.tracker.set_volume(round(self.world.of(tip).liquid, 6))
            if place:
                place.resource.tracker.set_volume(round(self._vessel(place).volume, 6))

    async def _plunge(self, pipette: Pipette, to: float, speed: float) -> None:
        begin = pipette.plunger
        if abs(to - begin) < 1e-6:
            return
        seconds = abs(to - begin) / speed

        def show(t: float) -> None:
            pipette.plunger = begin + (to - begin) * min(t / seconds, 1)
            self._show_plunger(pipette)
        await self.clock.work(seconds, show, quick=True)

    async def _plunger_home(self, pipette: Pipette) -> None:
        await self._plunge(pipette, speeds.PLUNGER_TOP, speeds.PLUNGER_HOME_SPEED)
        await self._plunge(pipette, speeds.PLUNGER_BOTTOM, speeds.PLUNGER_HOME_SPEED)

    def _check_reach(self, pipette: Pipette, x: float, y: float, z: float) -> None:
        reach = self.model.reach()
        lows, highs = zip(reach["x"], reach["y"], (self.bottom[pipette.mount], self.top[pipette.mount]))
        for axis, value, low, high in zip("xyz", (x, y, z), lows, highs):
            if not low - 0.01 <= value <= high + 0.01:
                raise Refused("MoveOutOfBoundsError",
                              f"the nozzles cannot go to {axis} = {value:.1f} mm on the deck, only from {low:.1f} to {high:.1f}")

    async def _to(self, pipette: Pipette, x: float, y: float, z: float, speed: float | None, look: bool = True, taking=()) -> None:
        """One straight move of the nozzles. Only the mount that works goes down; the other one waits at the top."""
        self._check_reach(pipette, x, y, z)
        move = Straight((self.x, self.y, pipette.z), (x, y, z), speed)
        if not move.seconds:
            return
        if look and self.watch:
            self.watch.look(self, pipette, move, taking)    # raises if something is in the way

        def show(t: float) -> None:
            self.x, self.y, pipette.z = move.at(t)
            if move.start[:2] != move.end[:2]:
                self.model.set_gantry(self.x, self.y)
            if move.start[2] != move.end[2]:
                self.model.set_mount_z(pipette.mount, pipette.z)
        await self.clock.work(move.seconds + speeds.BETWEEN, show)
