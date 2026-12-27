"""What the machines do while they work, as short films: which part moves from when to when.

    film = Film()
    film.move(2.3, lambda f: reader.move_tray(1 - f))       # for the next 2.3 seconds; f goes from 0 to 1
    film.wait()                                             # the time that is left goes in here, see `fit`
    film.move(2.3, reader.move_tray)
    film.fit(60)                                            # the whole film takes 60 lab seconds
    film.show(12.5)                                         # everything as it is after 12.5 seconds. Only forwards

How long a machine works is known elsewhere (src/cell/times, standins.json). A film only fills that time: one that is too long is played
faster, one that is too short gets a rest where the machine measures, seals or waits. `play` runs a film with the lab clock.
"""

import asyncio
import math

from pylabrobot.resources import Coordinate, Plate, Resource, ResourceHolder

from .machine_models import TRAYS

PICTURE = 0.033     # real seconds from one position of a moving part to the next


class Film:
    def __init__(self):
        self._clips: list[tuple] = []       # start, end, what to do with a number from 0 to 1, and the pace
        self.pace: float | None = None      # for all that is added from now on: how fast the speed "auto" may show it, None: slowly
        self._next = 0                      # the number of the first clip that is not over
        self.seconds = 0.0
        self._rest: int | None = None       # the number of the clip before which the rest goes in

    def move(self, seconds: float, act, gently: bool = True) -> None:
        """`act(f)` during the next `seconds`. `gently`: it starts and stops slowly."""
        self._clips.append((self.seconds, self.seconds + seconds, act if not gently else lambda f: act(f * f * (3 - 2 * f)), self.pace))
        self.seconds += seconds

    def do(self, act) -> None:
        """Something that needs no time, such as a plate that changes its carrier."""
        self.move(0, lambda _: act())

    def slide(self, part, value: float, seconds: float) -> None:
        """A part of a model goes from where it is then to `value`, in mm or degrees."""
        begin = []

        def act(f):
            if not begin:
                begin.append(part.value)
            part.set_value(value if f == 1 else begin[0] + (value - begin[0]) * f)
        self.move(seconds, act)

    def wait(self) -> None:
        self._rest = len(self._clips)

    def fit(self, seconds: float) -> "Film":
        """Make the whole film exactly so long."""
        if self._rest is not None and seconds >= self.seconds:
            more = seconds - self.seconds
            self._clips = [(start + more, end + more, *clip) if k >= self._rest else (start, end, *clip)
                           for k, (start, end, *clip) in enumerate(self._clips)]
        elif self.seconds:
            faster = seconds / self.seconds
            self._clips = [(start * faster, end * faster, *clip) for start, end, *clip in self._clips]
        self.seconds = seconds
        return self

    def scenes(self) -> list[tuple]:
        """When something moves, as pairs of seconds, with the pace if there is one. The speed "auto" passes the time between them quickly."""
        found: list[tuple] = []
        for start, end, _, pace in self._clips:
            if end > start:
                extra = (pace,) if pace else ()
                if found and start - found[-1][1] < 0.01 and found[-1][2:] == extra:
                    start = found.pop()[0]
                found.append((start, end, *extra))
        return found

    def show(self, t: float) -> None:
        """Every clip gets its last picture, however fast time goes, and in the right order."""
        while self._next < len(self._clips) and self._clips[self._next][0] <= t:
            start, end, act, _ = self._clips[self._next]
            if t < end:
                act((t - start) / (end - start))
                return
            act(1)
            self._next += 1


async def play(clock, seconds: float, show, watched: bool, scenes=None) -> None:
    """Lab time passes, and meanwhile `show(t)` is called again and again with the seconds since the start; and once at the end.
    `scenes`: see `Clock.work`.

    If nobody looks, only the end counts, so nothing gets slower.
    """
    if not watched:
        await clock.work(seconds, scenes=scenes)
        show(seconds)
        return
    start = await clock.now()
    work = asyncio.create_task(clock.work(seconds, since=start, scenes=scenes))
    try:
        while not work.done():
            show(min(max(await clock.now() - start, 0), seconds))
            await asyncio.wait({work}, timeout=PICTURE)
        await work
        show(seconds)
    finally:
        work.cancel()                       # does nothing, unless we were cancelled ourselves


# ---- plates

def hand_on(plate: Plate, holder) -> None:
    """The plate changes its carrier. It stays where it is in the room, and keeps its direction."""
    turned = round(plate.get_absolute_rotation().z - holder.get_absolute_rotation().z) % 360
    plate.unassign()
    plate.rotate_to(z=turned)
    holder.assign_child_resource(plate)


def hang(plate: Plate, hand: Resource) -> None:
    """The plate becomes a part of the hand of a robot, without moving in the room."""
    turned, plate_turned = hand.get_absolute_rotation().z, plate.get_absolute_rotation().z
    away = plate.get_absolute_location() - hand.get_absolute_location()
    c, s = math.cos(math.radians(turned)), math.sin(math.radians(turned))
    plate.unassign()
    plate.rotate_to(z=plate_turned - turned)
    hand.assign_child_resource(plate, Coordinate(away.x * c + away.y * s, away.y * c - away.x * s, away.z))


# ---- incubators and freezer

def transport(model, way) -> Film:
    """`way`: what `fetch` or `store` of the model gives, the whole way of a plate in the order of the maker's video.

    The Cytomat and the BenchCel show it themselves: all their positions were tried for contacts. The freezer has a list of steps.
    """
    film = Film()
    for tower in getattr(model, "towers", {}).values():
        film.do(tower.stop)                 # only a tower that stands still can be reached
    if hasattr(way, "show"):
        film.move(way.seconds, lambda f: way.show(f * way.seconds), gently=False)
        return film
    for step in way:
        if step.part == "plate":
            film.do(lambda step=step: model.pass_plate(step))
        else:
            film.slide(model.parts[step.part], step.value, step.seconds)
    return film


# ---- machines that take the plate in on a tray

def treat(machine: str, model, job: str = "") -> Film:
    """The tray goes in with the plate, the machine works, and the tray comes out again. `job`: what the program calls it, "closing P1"."""
    film, tray = Film(), TRAYS[machine]

    def seconds(part: str) -> float:
        return next(motion["seconds"] for motion in model.spec["motions"] if motion["part"] == part)

    def go(out: bool, seconds: float) -> None:
        film.move(seconds, lambda f: tray(model, f if out else 1 - f))
    if machine == "camera_reader":
        go(False, 1.3)                      # in is quicker than out: cytation-5 videos
        film.do(lambda: model.lamp.show("blue"))
        film.wait()
        film.do(lambda: model.lamp.show("green"))
        go(True, seconds("carrier"))
    elif machine == "tecan":
        go(False, seconds("tray"))
        film.do(lambda: model.lamp.show("green"))
        film.wait()
        film.do(lambda: model.lamp.show(None))
        go(True, seconds("tray"))
    elif machine == "sealer":
        film.do(lambda: model.show_state("sealing"))
        steps = model.seal(seconds=2)
        for step in steps[:1]:              # the tray, in
            film.slide(model.parts[step.part], step.value, step.seconds)
        film.wait()                         # the film is laid over the plate and cut
        for step in steps[1:]:
            if step.part == "plate":
                film.do(lambda step=step: model.pass_plate(step))       # from now on it carries its film
            else:
                film.slide(model.parts[step.part], step.value, step.seconds)
        film.do(lambda: model.show_state("ready"))
    elif machine == "capper" and hasattr(model.rack, "capped"):         # a rack of tubes
        return transport(model, model.recap() if "closing" in job else model.decap())
    elif machine == "capper":               # a plate has no caps, so the head stays up
        film.do(lambda: model.show_state("recapping" if "closing" in job else "decapping"))
        go(False, seconds("tray") + seconds("door"))
        film.wait()
        go(True, seconds("tray") + seconds("door"))
        film.do(lambda: model.show_state("ready"))
    return film
