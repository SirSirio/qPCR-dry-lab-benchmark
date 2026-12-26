"""A mock server of the Cytomat 2 C450-LiN incubator with two Tower Shakers, 32 slots:

    python -m src.cell.mocks.cytomat --name incubator       (or --name cold, the same machine at 4 °C)

It speaks the text lines of the real serial port, over TCP. It keeps no list of plates: like the real
machine it only has sensors, and asks the world what stands on the transfer station and on the shovel.
A move is a chain of small steps in lab time, so the sensors are right at every moment.

Every answer has a label that says where it comes from:

    recorded    seen on a real machine. None here: PyLabRobot's own tests do not say what was recorded
    manual      printed in a manual of Thermo
    inferred    from PyLabRobot's code, its tests or its copy of the code tables
    invented    ours. The text starts with SIM-UNVERIFIED, so the driver cannot take it for a real one

Sources: docs/equipment/deep-dive/cytomat.md, sections 6, 8 and 9.
"""

import argparse
import asyncio
import math
import re
import traceback

from ..net import announce
from ..times import timing
from .common import connect, log

TIME = timing("cytomat")
SLOTS, TOWERS = 32, 2

# Refusals: nothing moves. inferred: PyLabRobot's copy of table 76. 01, 02, 31 and 32 are also in the older manual.
BUSY, UNKNOWN_COMMAND, WRONG_STRUCTURE, WRONG_PARAMETER, UNKNOWN_SLOT = "er 01", "er 02", "er 03", "er 04", "er 05"
UNABLE = "er 10"            # inferred, weak: the table has this code, but that it means "not initialised yet" is our guess
SHOVEL_IS_OUT, SHOVEL_FULL, SHOVEL_EMPTY = "er 12", "er 21", "er 22"
STATION_EMPTY, STATION_FULL = "er 31", "er 32"
SHAKER_NOT_INITIALISED, NOT_SHAKING, SHAKING_ALREADY = "er 64", "er 69", "er 70"

# Errors that end a move, read with `ch:be`. The codes and their meaning: manual (50069763, section 3.6).
# inferred, weak: that an EMPTY slot ends in 02 and a FULL one in 03. cytomat.md (section 8, faults 4 and 5) names
# three possible answers for each: "er 29", "be 13" or "be 02", and "er 28", "be 14" or "be 03". Which one a unit gives
# is not known.
PLATE_NOT_LOADED, PLATE_NOT_UNLOADED = 0x02, 0x03

# invented: the real machine knows these commands, we do not play them and do not know its answer
NOT_PLAYED = {"mv:wh", "mv:hw", "mv:hs", "mv:sh", "mv:sn", "ch:ba", "ch:sw", "ch:io", "ll:io"}
NOT_PLAYED_ANSWER = "SIM-UNVERIFIED this command is not part of the digital model"

# Target of temperature (°C), CO2 (%), humidity (%). 37, 5 and 4 are the lab's plan. 80 is the maker's limit
# with shakers at 37 °C. The cold one needs no CO2; its humidity is an estimate.
CLIMATE = {"incubator": {"it": 37, "ic": 5, "ih": 80}, "cold": {"it": 4, "ic": 0, "ih": 60}}


class MoveStopped(Exception):
    """A sensor says that a step did not work. The machine stops there and sets its error register."""

    def __init__(self, code: int):
        self.code = code


class Climate:
    """One controlled value. It creeps to its target."""

    def __init__(self, target: float):
        self.target = self._from = target
        self._since = 0.0

    def set(self, target: float, now: float) -> None:
        self._from, self._since, self.target = self.value(now), now, target

    def value(self, now: float) -> float:
        return self.target + (self._from - self.target) * math.exp((self._since - now) / TIME["climate"])


class Cytomat:
    def __init__(self, name: str, clock, world):
        self.station, self.shovel = name, f"{name}.shovel"
        self._name, self._clock, self._world = name, clock, world
        self._turn = asyncio.Lock()             # one line after the other, also with two connections
        self._busy = self._ready = self._initialised = False
        self._error = 0
        self._gate_open = self._shovel_out = False
        self._at_gate = False                   # where the handler looks: to the gate or to a tower
        self._shaker_initialised = self._shaking = False
        self._rpm = [300, 300]                  # estimate: what the machine is set to before anybody sets it
        self._climate = {command: Climate(target) for command, target in CLIMATE[name].items()}
        self._moving = None                     # the task that works on a move
        self._time = 0.0                        # lab time at the end of the last step of a move

    async def answer(self, line: str) -> str:
        async with self._turn:
            reply = await self._answer(line)
        if not line.startswith(("ch:", "?:")) or reply.startswith(("er", "SIM")):      # questions would flood the log
            log(await self._clock.now(), "line", machine=self._name, got=line, reply=reply)
        return reply

    async def _answer(self, line: str) -> str:
        if line == "?:2000:00::c2":
            return state_of_the_incubator()
        parts = re.fullmatch(r"(\w\w:\w\w)(?: (.+))?", line)
        if not parts:
            return WRONG_STRUCTURE
        command, words = parts[1], (parts[2] or "").split()
        if command in NOT_PLAYED:
            return NOT_PLAYED_ANSWER
        family, name = command.split(":")
        if family == "ch":
            return await self._question(name, words)
        if command == "rs:be":
            self._error = 0
            return await self._ok()
        if command == "se:pb":
            return await self._set_rpm(words)
        if family == "ll" and name in self._climate:
            return await self._set_climate(name, words)
        if command in ("mv:st", "mv:ts", "mv:sw", "mv:ws", "mv:wt", "mv:tw"):
            return await self._carry_or_refuse(name, words)
        if family == "ll":
            return await self._small_move(name, words)
        return UNKNOWN_COMMAND

    # ---- questions: answered at once, also during a move and while the clock is paused

    async def _question(self, name: str, words: list[str]) -> str:
        match name:
            case "bs":                                          # manual
                return f"bs {await self._status(ready_is_read=True)}"
            case "be":                                          # manual
                return f"be {self._error:02x}"
            case "bw":                                          # manual. A healthy machine has no warnings
                return "bw 00"
            case "ts":                                          # inferred
                return f"ts {await self._sensors():08x}"
            case "it" | "ic" | "ih":                            # inferred: target, then the real value
                climate = self._climate[name]
                return f"{name} {climate.target:+05.1f} {climate.value(await self._clock.now()):+05.1f}"
            case "as":                                          # inferred: one bit for each tower
                return f"as {3 if self._shaking else 0}"
            case "pb":                                          # inferred
                match words:
                    case ["01"]:
                        return f"pb {TOWERS:04}"
                    case ["20" | "21" as tower]:
                        return f"pb {self._rpm[int(tower) - 20]:04}"
                    case ["30" | "31"]:                         # this tower is in use
                        return "pb 0001"
                return NOT_PLAYED_ANSWER                        # invented: the machine has many more settings
        return UNKNOWN_COMMAND

    async def _status(self, ready_is_read: bool = False) -> str:
        """The overview register, eight yes/no answers in one number. manual

        Ready can be read only once (manual). Take it back before we wait for the world's answer: a move that
        ends during that wait sets it anew, and the next question must still find it.
        """
        # Our own flags first: if a move ends right now, the plates we ask for next are not older than "ready".
        bits = self._busy * 0x01 | self._ready * 0x02 | bool(self._error) * 0x08 | self._gate_open * 0x20
        if ready_is_read:
            self._ready = False
        on_shovel, on_station = await self._plates_seen()
        bits |= on_shovel * 0x10 | on_station * 0x80
        return f"{bits:02x}"        # 0x04 warning and 0x40 front door never happen in a healthy machine

    async def _plates_seen(self) -> tuple[bool, bool]:
        """Is there a plate on the shovel, and on the station? In one question to the world: with two, a plate
        that moves in between would be seen at both places, or at none."""
        places = {plate["place"] for plate in (await self._world.plates()).values()}
        return self.shovel in places, self.station in places

    async def _sensors(self) -> int:
        """The sensors one by one. inferred: the bits have these names in PyLabRobot.

        Bit 3 is called "turntable initialised". That it is 0 until the first `ll:in` and 1 ever after is
        our guess. Bit 0, the same for the height, stays 0 as in the only answer that we know.
        """
        on_shovel, on_station = await self._plates_seen()
        bits = {1: not self._at_gate, 2: not self._shovel_out, 3: self._initialised, 5: self._at_gate, 6: self._shovel_out,
                7: not self._busy, 8: on_shovel, 12: self._gate_open, 13: not self._gate_open,
                18: on_station}
        return sum(1 << bit for bit, on in bits.items() if on)

    # ---- settings: done at once

    async def _ok(self) -> str:
        return f"ok {await self._status()}"                     # manual: ok and the overview register

    async def _set_rpm(self, words: list[str]) -> str:
        if len(words) != 2 or words[0] not in ("20", "21") or not re.fullmatch(r"\d{4}", words[1]):
            return WRONG_PARAMETER
        self._rpm[int(words[0]) - 20] = int(words[1])
        return await self._ok()

    async def _set_climate(self, name: str, words: list[str]) -> str:
        if len(words) != 1 or not re.fullmatch(r"-?\d+(\.\d+)?", words[0]):
            return WRONG_PARAMETER
        self._climate[name].set(float(words[0]), await self._clock.now())
        return await self._ok()

    # ---- moves: "ok 01" now, the work afterwards

    async def _carry_or_refuse(self, way: str, words: list[str]) -> str:
        """`mv:XY` carries a plate from X to Y. s: a slot, t: the transfer station, w: wait, on the shovel.

        invented: a move is accepted while the error register is still set, here and in `_small_move`. cytomat.md,
        section 8: "not found". It is the harder case for the program, because the driver then reports the old error again.
        """
        if self._busy:
            return BUSY
        if not self._initialised:
            return UNABLE
        slot = None
        if "s" in way:
            if len(words) != 1 or not re.fullmatch(r"\d{4}", words[0]):
                return WRONG_PARAMETER
            slot = int(words[0])
            if not 1 <= slot <= SLOTS:
                return UNKNOWN_SLOT
        if "t" in way:
            there = await self._world.at(self.station)
            if way[0] == "t" and not there:
                return STATION_EMPTY
            if way[1] == "t" and there:
                return STATION_FULL
        if self._shovel_out:
            return SHOVEL_IS_OUT
        loaded = await self._world.at(self.shovel)
        if way[0] == "w" and not loaded:
            return SHOVEL_EMPTY
        if way[0] != "w" and loaded:
            return SHOVEL_FULL
        return await self._start(self._carry(way, f"{self._name}.slot{slot}"))

    async def _small_move(self, name: str, words: list[str]) -> str:
        works = {("in", ()): self._initialise, ("vi", ()): self._initialise_shakers,
                 ("va", ()): self._start_shaking, ("vd", ()): self._stop_shaking,
                 ("gp", ("001",)): self._close_gate, ("gp", ("002",)): self._open_gate_alone,
                 ("sp", ("001",)): self._shovel_in, ("sp", ("002",)): self._reach_out}
        if name not in ("in", "vi", "va", "vd", "gp", "sp"):
            return UNKNOWN_COMMAND
        if (name, tuple(words)) not in works:
            return WRONG_PARAMETER
        if self._busy:
            return BUSY
        if name == "va" and not self._shaker_initialised:
            return SHAKER_NOT_INITIALISED
        if name == "va" and self._shaking:
            return SHAKING_ALREADY
        if name == "vd" and not self._shaking:
            return NOT_SHAKING
        return await self._start(works[name, tuple(words)]())

    async def _start(self, work) -> str:
        self._busy, self._ready = True, False
        joined = asyncio.Event()
        self._moving = asyncio.create_task(self._work(work, joined))
        await joined.wait()         # only now may the program hear "ok": else it falls asleep and the clock jumps
        return "ok 01"              # manual. It means "accepted", not "done"

    async def _work(self, work, joined: asyncio.Event) -> None:
        try:
            await self._clock.join()
            self._time = await self._clock.now()
            joined.set()
            log(self._time, "start", machine=self._name)
            try:
                await work
                self._ready = True
            except MoveStopped as stopped:
                self._error = stopped.code
            self._busy = False
            log(self._time, "end", machine=self._name, error=f"{self._error:02x}")
            await self._clock.leave()
        except Exception:
            traceback.print_exc()   # a mistake of ours, or the clock is gone: for the private log

    async def _spend(self, step: str) -> None:
        """One step begins where the last one ended, so small delays do not add up."""
        self._time = await self._clock.work(TIME[step], since=self._time)

    async def _carry(self, way: str, slot: str) -> None:
        for place, handle in zip(way, (self._take, self._give)):
            if place == "s":
                await self._travel(to_gate=False)
                await handle(slot)
            elif place == "t":
                await self._travel(to_gate=True)
                await self._open_gate()
                await handle(self.station)
                await self._close_gate()

    async def _travel(self, to_gate: bool) -> None:
        await self._spend("travel")
        self._at_gate = to_gate

    async def _take(self, place: str) -> None:
        await self._shovel_moves(place, self.shovel, PLATE_NOT_LOADED)

    async def _give(self, place: str) -> None:
        await self._shovel_moves(self.shovel, place, PLATE_NOT_UNLOADED)

    async def _shovel_moves(self, src: str, dst: str, problem: int) -> None:
        """Out, lift or lower, back in. Then the sensor on the shovel tells whether it worked."""
        await self._reach_out()
        result = await self._world.transfer(self._name, src, dst, t=self._time)
        await self._shovel_in()
        if result != "moved":
            raise MoveStopped(problem)

    async def _reach_out(self) -> None:
        await self._spend("half_shovel")
        self._shovel_out = True

    async def _shovel_in(self) -> None:
        await self._spend("half_shovel")
        self._shovel_out = False

    async def _open_gate(self) -> None:
        await self._spend("gate_wait")
        self._gate_open = True

    async def _open_gate_alone(self) -> None:
        await self._spend("gate")
        self._gate_open = True

    async def _close_gate(self) -> None:
        await self._spend("gate")
        self._gate_open = False

    async def _initialise(self) -> None:
        """All motors look for their zero point. inferred: afterwards the shakers stand still and need `ll:vi`."""
        self._shaking = self._shaker_initialised = False
        await self._spend("initialise")
        # invented: no source says what happens to a plate on the shovel. We let it fall, the bad case.
        if await self._world.at(self.shovel):
            await self._world.transfer(self._name, self.shovel, "floor", t=self._time)
        self._gate_open = self._shovel_out = self._at_gate = False
        self._initialised = True

    async def _initialise_shakers(self) -> None:
        await self._spend("shaker_initialise")
        self._shaker_initialised = True

    async def _start_shaking(self) -> None:
        await self._spend("shaker_start_stop")
        self._shaking = True

    async def _stop_shaking(self) -> None:
        await self._spend("shaker_start_stop")
        self._shaking = False


def state_of_the_incubator() -> str:
    """Six alarm registers, all 0: no alarm. inferred: the frame is known from PyLabRobot, with a checksum at the end."""
    fields = "00000000;0000;0000;0000;0000;0000"
    frame = f"!:2000:{len(fields):02x}:{fields}:"
    checksum = 0xFF
    for byte in frame.encode():
        checksum ^= byte
    return f"{frame}{checksum:02x}"


async def main(name: str) -> None:
    clock, world, _ = await connect(name)
    machine = Cytomat(name, clock, world)

    async def serve(reader, writer):
        try:
            while True:
                line = (await reader.readuntil(b"\r")).decode("ascii", "replace").strip()
                writer.write((await machine.answer(line)).encode() + b"\r")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, OSError):
            pass            # the cable was pulled. The machine finishes its move alone
        finally:
            writer.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    announce(name, server.sockets[0].getsockname()[1])
    await server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="The mock server of an incubator.")
    parser.add_argument("--name", choices=CLIMATE, required=True, help="its name in the lab")
    asyncio.run(main(parser.parse_args().name))
