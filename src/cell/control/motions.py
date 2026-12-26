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

from pylabrobot.resources import Coordinate, Plate, Resource, ResourceHolder

from .machine_models import TRAYS

PICTURE = 0.033     # real seconds from one position of a moving part to the next


class Film:
    def __init__(self):
        self._clips: list[tuple] = []       # start, end, what to do with a number from 0 to 1
        self._next, self._running = 0, []   # the first clip that has not begun, and those that have begun and not ended
        self.seconds = 0.0
        self._rest: int | None = None       # the number of the clip before which the rest goes in

    def move(self, seconds: float, act, together: bool = False) -> None:
        """`act(f)` during the next `seconds`. `together`: beside the clip before, not after it."""
        start = self._clips[-1][0] if together else self.seconds
        self._clips.append((start, start + seconds, act))
        self.seconds = max(self.seconds, start + seconds)

    def do(self, act) -> None:
        """Something that needs no time, such as a plate that changes its carrier."""
        self.move(0, lambda _: act())

    def slide(self, part, value: float, seconds: float, together: bool = False) -> None:
        """A part of a model goes from where it is then to `value`, in mm or degrees."""
        begin = []

        def act(f):
            if not begin:
                begin.append(part.value)
            part.set_value(value if f == 1 else begin[0] + (value - begin[0]) * f)
        self.move(seconds, act, together)

    def wait(self) -> None:
        self._rest = len(self._clips)

    def fit(self, seconds: float) -> "Film":
        """Make the whole film exactly so long."""
        if self._rest is not None and seconds >= self.seconds:
            more = seconds - self.seconds
            self._clips = [(start + more, end + more, act) if k >= self._rest else (start, end, act)
                           for k, (start, end, act) in enumerate(self._clips)]
        elif self.seconds:
            faster = seconds / self.seconds
            self._clips = [(start * faster, end * faster, act) for start, end, act in self._clips]
        self.seconds = seconds
        return self

    def show(self, t: float) -> None:
        """Every clip gets its last picture, however fast time goes, and in the right order."""
        for clip in self._running[:]:
            self._picture(clip, t)
        while self._next < len(self._clips) and self._clips[self._next][0] <= t:
            clip = self._clips[self._next]
            self._next += 1
            self._running.append(clip)
            self._picture(clip, t)

    def _picture(self, clip: tuple, t: float) -> None:
        start, end, act = clip
        if t >= end:
            self._running.remove(clip)
            act(1)
        else:
            f = (t - start) / (end - start)
            act(f * f * (3 - 2 * f))        # it starts and stops gently


async def play(clock, seconds: float, show, watched: bool) -> None:
    """Lab time passes, and meanwhile `show(t)` is called again and again with the seconds since the start; and once at the end.

    If nobody looks, only the end counts, so nothing gets slower.
    """
    if not watched:
        await clock.work(seconds)
        show(seconds)
        return
    start = await clock.now()
    work = asyncio.create_task(clock.work(seconds, since=start))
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


# ---- the incubators

def cytomat(model, steps) -> Film:
    """`steps` are model.fetch(tower, level) or model.store(tower, level): the whole transport, in the order of the maker's video."""
    film = Film()
    for tower in model.towers.values():
        film.do(tower.stop)                 # only a tower that stands still can be reached
    for step in steps:
        if step.part == "plate":
            film.do(lambda step=step: model.pass_plate(step))
        else:
            film.slide(model.parts[step.part], step.value, step.seconds)
    return film


def freezer(model, slot: int, storing: bool) -> Film:
    """The handler brings a plate from the station into a slot, or the other way round."""
    film, number = Film(), model._numbers
    contact = {"gate": number["transfer height"],
               slot: number["lowest level"] + (slot - 1) % model.levels * number["level pitch"]}     # there the plate changes its carrier
    ways = {"gate": lambda above: model.height_at_transfer(above), slot: lambda above: model.height_at_slot(slot, above)}
    places = {"gate": model.transfer, slot: model.slots[slot]}
    rest = model.lift.value, model.turntable.value

    def seconds(part, name) -> float:
        return next(motion["seconds"] for motion in model.spec["motions"] if motion["part"] == name)
    turn, push, gate = seconds(model.turntable, "turntable"), seconds(model.shovel, "shovel"), seconds(model.gate, "gate")
    lift = seconds(model.lift, "lift")

    def visit(where, take: bool) -> None:
        """In under the plate and up, or in above the place and down."""
        film.slide(model.lift, ways[where](not take), lift / 2)
        film.move(push, model.push_shovel)
        film.slide(model.lift, contact[where], 0.4)
        film.do(lambda: _pass(places[where], model.on_shovel) if take else _pass(model.on_shovel, places[where]))
        film.slide(model.lift, ways[where](take), 0.4)
        film.move(push, lambda f: model.push_shovel(1 - f))

    def face(where) -> None:
        heading = model.headings["gate" if where == "gate" else model.stacker_of(where)]
        film.slide(model.turntable, heading, turn)

    for where, take in (("gate", True), (slot, False)) if storing else ((slot, True), ("gate", False)):
        if where == "gate":
            film.slide(model.gate, model.gate.end, gate)
        face(where)
        visit(where, take)
        if where == "gate":
            film.slide(model.turntable, model.headings[model.stacker_of(slot)], turn)
            film.slide(model.gate, model.gate.start, gate)
    film.slide(model.lift, rest[0], lift / 2)
    film.slide(model.turntable, rest[1], turn / 2, together=True)
    return film


def _pass(source: ResourceHolder, target: ResourceHolder) -> None:
    if source.resource is not None:
        hand_on(source.resource, target)


# ---- machines that take the plate in on a tray

def treat(machine: str, model, job: str = "") -> Film:
    """The tray goes in with the plate, the machine works, and the tray comes out again."""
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
        film.do(lambda: (model.seal_button.show("busy"), model.status.show("heating")))
        go(False, seconds("tray"))
        plate = model.plate_place.resource
        height = max(plate.get_size_z() if plate else 0, model._sizes["lowest plate without adapter"])
        film.move(2, _feeder(model))
        film.move(seconds("heater"), _presser(model, height))
        film.wait()
        film.move(seconds("heater"), lambda f, down=_presser(model, height): down(1 - f))
        go(True, seconds("tray"))
        film.do(lambda: (model.seal_button.show("ready"), model.status.show("ready")))
    elif machine == "capper":
        film.do(lambda: (model.lamp.show("orange"), model.screen.show("recapping" if job == "closing" else "decapping")))
        go(False, seconds("tray") + seconds("door"))
        rack = model.rack
        way = min(max(model.head_way_to(rack), 0), model.head.end) if rack else 0
        film.slide(model.head, way, seconds("head"))
        film.wait()
        film.slide(model.head, model.head.start, seconds("head"))
        go(True, seconds("tray") + seconds("door"))
        film.do(lambda: (model.lamp.show("green"), model.screen.show("home")))
    return film


def _feeder(model):
    """The roll turns by the film for one plate."""
    done = [0.0]

    def act(f):
        length = model._sizes["film length per seal"]
        model.feed_film(length * (f - done[0]))
        done[0] = f
    return act


def _presser(model, height: float):
    """The hot block comes down until it touches the plate."""
    way = min(model.heater.end, model._sizes["heater bottom"] - model._sizes["seat height"] - height)
    return lambda f: model.heater.slide_to(way * f)


# ---- the stacker

def stacker(model, plate: Plate, nest: ResourceHolder, x: float, seat: float, number: int = 1) -> Film:
    """The robot takes the lowest plate of a stack and puts it on the nest beside the machine."""
    film, rest = Film(), model.axes
    at_stack, at_nest = model.axes_for_stack(number), model.axes_for_place(x, seat)
    low = model.numbers["gripper limits"][0]
    shut = low + model.numbers["pin gap when open"] - 85.48

    def grip(value: float):
        return lambda f, start=rest["gripper"]: model.set_axes(gripper=(start + (value - start) * f) if value != low else shut + (low - shut) * f)
    film.do(lambda: model.show(number, "green"))
    film.slide(model.carriage, at_stack["x"], 1.0)
    film.slide(model.head, at_stack["z"], 0.6)
    film.move(0.3, grip(shut))
    film.move(0.3, lambda f: model.open_clamps(number, f))
    film.do(lambda: hand_on(plate, model.gripper_place))
    film.slide(model.head, at_nest["z"], 0.6)
    film.move(0.3, lambda f: model.open_clamps(number, 1 - f))
    film.slide(model.carriage, at_nest["x"], 0.3)
    film.slide(model.arms, at_nest["theta"], 0.8)
    film.do(lambda: hand_on(plate, nest))
    film.move(0.3, grip(low))
    film.slide(model.arms, 0, 0.8)
    film.slide(model.carriage, rest["x"], 1.0)
    film.slide(model.head, rest["z"], 0.6, together=True)
    film.do(lambda: model.show(number, None))
    return film


# ---- a plate in a gripper that PyLabRobot does not draw

def glide(plate: Plate, target: Resource, holder, height: float = 60) -> Film:
    """The pipetting robot's own gripper: up, over, down. The plate hangs in the room meanwhile."""
    film = Film()
    root = plate.get_root()
    start = plate.get_absolute_location()
    goal = target.get_absolute_location("c", "c", "b") - plate.get_absolute_location("c", "c", "b") + start
    top = max(start.z, goal.z) + height

    def loose():
        turned = plate.get_absolute_rotation().z
        plate.unassign()
        plate.rotate_to(z=turned)
        root.assign_child_resource(plate, start)

    def to(a: Coordinate, b: Coordinate):
        def act(f):
            plate.location = a + Coordinate((b.x - a.x) * f, (b.y - a.y) * f, (b.z - a.z) * f)
        return act
    film.do(loose)
    film.wait()
    for seconds, a, b in ((2, start, Coordinate(start.x, start.y, top)),
                          (5, Coordinate(start.x, start.y, top), Coordinate(goal.x, goal.y, top)), (2, Coordinate(goal.x, goal.y, top), goal)):
        film.move(seconds, to(a, b))
    film.do(lambda: hand_on(plate, holder))
    return film
