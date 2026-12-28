"""The pipetting robot Opentrons OT-2 as PyLabRobot resources, with its 3D models.

    deck = OTDeck()
    robot = OT2Model(deck)                  # P20 8-channel on the left mount, P300 8-channel on the right one
    robot.set_gantry(130.0, 142.0)          # the BACK nozzle of the active pipette, in mm on the deck
    robot.set_mount_z("left", 60)           # height of its nozzles over the deck
    robot.set_plunger("left", 1)            # 0 = up, 1 = pressed to the bottom
    robot.set_ejector("left", 1)            # 0 = at rest, 1 = the tips are pushed off
    robot.shaft("left", 0)                  # where the tip of the back channel hangs: shaft.mount_tip(tip)
    robot.set_door(1); robot.set_lights(True); robot.home()

All places are in the frame of PyLabRobot's `OTDeck`: x to the right, y to the back, z = 0 on the deck, zero at the front left
corner of the DECK. (Opentrons' own coordinates start at slot 1: 115.65 further right, 68.03 further back.)

Nothing here takes time, and nothing checks collisions. A place that the real robot cannot reach raises a ValueError; only a height above the
top is taken as the top, see `set_mount_z`. Speeds, also for homing, and the places of the plunger motor stand in `robot.numbers`.

**One motor moves plunger and ejector.** On the real pipette the shaft goes from "top" to "bottom" for liquids, a little further to blow out, and
only from there on it pushes the ejector down. So an ejector never moves while the plunger is up: call `set_plunger(mount, 1)` before `set_ejector`.
"""

import pathlib
from typing import Dict, List, Optional

from pylabrobot.resources import Coordinate, Resource
from pylabrobot.resources.n_channel_pipettes import TipMountingShaft

from ..common.parts import NOTHING, BuiltByMachine, Lamp, Machine, Part, SlidingPart, TurningPart, mesh, values

FOLDER = pathlib.Path(__file__).resolve().parent
MOUNTS = ("left", "right")
CHANNELS = 8


class OT2Channel(BuiltByMachine, Resource):
    """One channel of a pipette. The viewer shows it in its list of tools. The nozzle itself is drawn with the pipette."""

    def __init__(self, name: str, size: List[float]):
        super().__init__(name, *size, category="pipette_channel")
        self.mesh = mesh(NOTHING)


class OT2Shaft(BuiltByMachine, TipMountingShaft):
    """The end of a nozzle, where a tip hangs."""


class OT2Pipette(Part):
    """An 8-channel GEN2 pipette with its plunger and its ejector. `shafts[0]` is the BACK channel (A) on both mounts."""

    def __init__(self, name: str, kind: str, data: dict, numbers: dict, turned: bool):
        low, high = data["boxes"]["body"]
        super().__init__(name, [h - l for l, h in zip(low, high)], FOLDER / data["glb"], category="pipette", model=f"Opentrons {data['label']} 8-channel")
        self.kind, self.turned = kind, turned
        self.lowest, self.highest = data["lowest"], data["highest"]
        self.corner = Coordinate(*low)                                  # from the end of the drawn back nozzle
        self.plunger = self._sliding("plunger", data, numbers["plunger travel"])
        self.ejector = self._sliding("ejector", data, numbers["ejector travel"])
        pitch = numbers["nozzle pitch"]
        across = 2 * numbers["P20 nozzle radii" if kind.startswith("p20") else "P300 nozzle radii"][0]
        self.shafts: List[TipMountingShaft] = []
        for channel in range(CHANNELS):
            drawn = CHANNELS - 1 - channel if turned else channel       # a turned pipette has its last drawn nozzle at the back
            place = Coordinate(-across / 2, -drawn * pitch - across / 2, 0) - self.corner
            holder = OT2Channel(f"{name}_channel_{channel}", [across, across, 8])
            shaft = OT2Shaft(f"{name}_shaft_{channel}", "friction", across, across, 8)
            shaft.mesh = mesh(NOTHING)
            holder.assign_child_resource(shaft, location=Coordinate.zero())
            self.assign_child_resource(holder, location=place)
            self.shafts.append(shaft)

    def _sliding(self, what: str, data: dict, travel: float) -> SlidingPart:
        low, high = data["boxes"][what]
        motion = {"part": what, "kind": "slide", "axis": "-z", "from": 0, "to": travel, "unit": "mm"}
        part = SlidingPart(f"{self.name}_{what}", [h - l for l, h in zip(low, high)], FOLDER / data[what], motion)
        home = Coordinate(*low) - self.corner
        self.assign_child_resource(part, location=home)
        part._home = home
        return part

    @property
    def tips(self) -> List[Optional[Resource]]:
        """The tip on each channel, back to front, or None."""
        return [shaft.tip for shaft in self.shafts]


class OT2Model(Machine):
    """The whole robot. It carries the deck that you give it at the true place, so labware on the deck stands in the machine.

    `left`, `right`: kind of the pipette on this mount, "p20_multi_gen2" or "p300_multi_gen2", or None for an empty mount.
    `active`: the mount that `set_gantry` means when it is not told. Default: the left one if it has a pipette.
    """

    def __init__(self, deck: Optional[Resource] = None, left: Optional[str] = "p20_multi_gen2", right: Optional[str] = "p300_multi_gen2",
                 active: Optional[str] = None, name: str = "ot2"):
        super().__init__(name, FOLDER, category="device")
        numbers = values(self.spec)
        self.numbers = numbers
        self.door: TurningPart = self.parts["door"]
        self.beam: SlidingPart = self.parts["beam"]
        self.carriage: SlidingPart = self.parts["carriage"]
        self.cable: SlidingPart = self.parts["cable"]                   # the bend of the flat cable, and the piece between it and the beam
        self.cable_middle: SlidingPart = self.parts["cable_middle"]
        self.mounts: Dict[str, SlidingPart] = {mount: self.parts[f"mount_{mount}"] for mount in MOUNTS}
        self.lights: Lamp = self.parts["lights"]                        # the strips; the others are their shine on the metal
        self.shine: List[Lamp] = [self.parts[name] for name in ("deck_light", "beam_light", "cover_light")]
        self.button_light: Lamp = self.parts["button_light"]
        self.button_light.show("blue")
        self.pipettes: Dict[str, Optional[OT2Pipette]] = {}
        for mount, kind in zip(MOUNTS, (left, right)):
            self.pipettes[mount] = self._hang(mount, kind) if kind is not None else None
        if active is None:
            active = "left" if self.pipettes["left"] or not self.pipettes["right"] else "right"
        self.active = self._known(active)
        self.deck: Optional[Resource] = None
        if deck is not None:
            self.assign_child_resource(deck, location=self.deck_place)

    # ------------------------------------------------------------------ how it is put together
    @property
    def deck_place(self) -> Coordinate:
        """Where the corner of the deck lies in the machine."""
        return Coordinate(0, self.numbers["frame front"], self.numbers["deck height"])

    def assign_child_resource(self, resource: Resource, location: Optional[Coordinate] = None, reassign: bool = True):
        done = super().assign_child_resource(resource, location=location, reassign=reassign)
        if resource.category == "deck":
            self.deck = resource
            for slot in resource.children:                              # the machine draws the slots; the viewer's grey sheets would flicker on them
                if getattr(slot, "mesh", None) is None:
                    slot.mesh = mesh(NOTHING)
        return done

    def _hang(self, mount: str, kind: str) -> OT2Pipette:
        known = self.spec["pipettes"]
        if kind not in known:
            raise ValueError(f"no model of a pipette {kind!r}; there are {', '.join(known)}")
        turned = mount == "right"                                       # its mounting plate looks to the other side
        pipette = OT2Pipette(f"{self.name}_{mount}_pipette", kind, known[kind], self.numbers, turned)
        carrier = self.mounts[mount]
        corner = Coordinate(*next(p["at"] for p in self.spec["parts"] if p["name"] == f"mount_{mount}"))
        # the end of the back nozzle, in the machine, as the gantry is drawn: at home
        x = self.carriage.drawn_at + (self.numbers["left mount from right mount"] if mount == "left" else 0)
        back = Coordinate(x, self.beam.drawn_at + self._half_row, pipette.highest) + self.deck_place
        if turned:
            pipette.rotate(z=180)
            front = back - Coordinate(0, 2 * self._half_row, 0)
            place = front - Coordinate(pipette.corner.x, pipette.corner.y, -pipette.corner.z)
        else:
            place = back + pipette.corner
        carrier.assign_child_resource(pipette, location=place - corner)
        return pipette

    def serialize(self) -> dict:
        saved = super().serialize()
        if "deck" in saved.get("made_with", {}):                        # the deck is saved as a child, like all labware on it
            saved["made_with"] = {key: value for key, value in saved["made_with"].items() if key != "deck"}
        return saved

    @property
    def _half_row(self) -> float:
        return (CHANNELS - 1) / 2 * self.numbers["nozzle pitch"]

    @staticmethod
    def _known(mount: str) -> str:
        if mount not in MOUNTS:
            raise ValueError(f"the OT-2 has a left and a right mount, not {mount!r}")
        return mount

    def pipette(self, mount: str) -> OT2Pipette:
        """The pipette on this mount."""
        found = self.pipettes[self._known(mount)]
        if found is None:
            raise ValueError(f"no pipette on the {mount} mount")
        return found

    # ------------------------------------------------------------------ gantry
    def _shift(self, mount: str) -> float:
        return self.numbers["left mount from right mount"] if self._known(mount) == "left" else 0.0

    def reach(self, mount: Optional[str] = None) -> Dict[str, tuple]:
        """Lowest and highest x and y that the back nozzle of this mount can go to, and z of its nozzles, in mm on the deck."""
        mount = mount or self.active
        pipette, shift = self.pipettes[self._known(mount)], self._shift(mount)
        found = {"x": (self.carriage.start + shift, self.carriage.end + shift),
                 "y": (self.beam.start + self._half_row, self.beam.end + self._half_row)}
        if pipette is not None:
            found["z"] = (pipette.lowest, pipette.highest)
        return found

    def _check(self, mount: str, axis: str, value: float, words: str) -> None:
        low, high = self.reach(mount)[axis]
        if not low - 1e-6 <= value <= high + 1e-6:                      # also refuses "not a number"
            raise ValueError(f"the {mount} pipette cannot go to {axis} = {value:g} mm; {words} from {low:g} to {high:g} mm on the deck")

    def set_gantry(self, x: float, y: float, mount: Optional[str] = None) -> None:
        """Move beam and carriage so that the back nozzle of the active pipette (or of `mount`) is over x, y on the deck."""
        mount = mount or self.active
        self._check(mount, "x", x, "it reaches")
        self._check(mount, "y", y, "its back nozzle reaches")
        self.carriage.set_value(min(max(x - self._shift(mount), self.carriage.start), self.carriage.end))
        self.beam.set_value(min(max(y - self._half_row, self.beam.start), self.beam.end))
        self._cable_follows()

    def _cable_follows(self) -> None:
        """The bend of the flat cable goes half as far as the beam, the piece between them about three quarters."""
        for piece in (self.cable, self.cable_middle):
            piece.move_to(self.beam.fraction)

    @property
    def gantry(self) -> Coordinate:
        """Where the back nozzle of the active pipette is now. z is 0 when this mount is empty."""
        return self.nozzle(self.active)

    def nozzle(self, mount: str) -> Coordinate:
        """The end of the back nozzle on this mount now, in mm on the deck."""
        pipette = self.pipettes[self._known(mount)]
        z = 0.0 if pipette is None else pipette.lowest + self.mounts[mount].value
        return Coordinate(self.carriage.value + self._shift(mount), self.beam.value + self._half_row, z)

    def set_mount_z(self, mount: str, z: float) -> None:
        """Move one mount up or down until the ends of its nozzles are z mm over the deck. A tip reaches lower by its own length.

        A z above the highest place moves the mount to the top and is no error: a program for the real robot may ask for a travel height or a home
        height that differs by some mm from the maker's drawing (176.02 mm for the P20, 192.44 for the P300, each plus or minus 5). Below the lowest
        place a ValueError says so.
        """
        pipette = self.pipette(mount)
        self._check(mount, "z", min(z, pipette.highest), "its nozzles go")
        way = self.mounts[mount]
        way.set_value(min(max(z - pipette.lowest, way.start), way.end))

    def home(self) -> None:
        """Both mounts up, carriage to the right, beam to the back, plungers and ejectors up: the place after homing."""
        for mount in MOUNTS:
            self.mounts[mount].move_to(1)
            if self.pipettes[mount]:
                self.set_plunger(mount, 0)
                self.set_ejector(mount, 0)
        for part in (self.carriage, self.beam):
            part.move_to(1)
        self._cable_follows()

    # ------------------------------------------------------------------ pipettes
    def set_plunger(self, mount: str, fraction: float) -> None:
        """0 = the plunger is up ("top" of the motor), as after taking in the full volume; 1 = at the bottom, where a dispense ends.

        For blowing out, the real motor goes 4.5 mm further. That is not shown: the plunger is inside of the pipette.
        """
        self.pipette(mount).plunger.move_to(fraction)

    def set_ejector(self, mount: str, fraction: float) -> None:
        """0 = at rest, 1 = down: the plate around the nozzles has pushed the tips off. Who calls this takes the tips off the shafts.

        The motor of the plunger does this at the end of its way, below the blow-out place (`numbers["plunger positions of the P20"]`).
        """
        self.pipette(mount).ejector.move_to(fraction)

    def shaft(self, mount: str, channel: int) -> TipMountingShaft:
        """The place where a tip hangs. Channel 0 is the BACK one (A), 7 the front one (H). Use `mount_tip` and `release_tip`."""
        if channel not in range(CHANNELS):
            raise ValueError(f"the pipettes have the channels 0 (back) to 7 (front), not {channel!r}")
        return self.pipette(mount).shafts[channel]

    # ------------------------------------------------------------------ door and lights
    def set_door(self, fraction: float) -> None:
        """0 = closed, 1 = folded up flat in front of the upper window."""
        self.door.move_to(fraction)

    def set_lights(self, on: bool) -> None:
        """The light strips under the side rails and behind the front strip, and their shine on deck, beam and cover."""
        for lamp in (self.lights, *self.shine):
            lamp.show("white" if on else None)
