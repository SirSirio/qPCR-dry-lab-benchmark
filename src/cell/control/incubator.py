"""The incubator as the lab's program uses it. The way there is plain PyLabRobot:

    incubator = Incubator(CytomatBackend("C2C_450_LIN", "COM4"), ..., racks=[tower1, tower2])
    await incubator.fetch_plate_to_loading_tray("P1")       # from its slot to the hand-over spot
    await incubator.take_in_plate(site)                     # from there into a slot

This class adds what a running lab needs: a time limit in lab time, one command after the other on the
one cable, the own slot of every plate, and the last lines of the machine for the screen.

After an error the machine keeps it in its error register, and the driver would blame it on the next plate.
So nothing moves until somebody has looked:

    await control.read_error()      # "02: MTP not loaded on handler shovel"
    await control.clear_error()     # never done by itself

PyLabRobot calls the hand-over spot "loading tray", Thermo calls it "transfer station".
"""

import asyncio
import math
import warnings

from pylabrobot.legacy.storage import Incubator
from pylabrobot.legacy.storage.cytomat.cytomat import CytomatBackend
from pylabrobot.legacy.storage.cytomat.constants import C10ErrorRegister
from pylabrobot.legacy.storage.cytomat.errors import (
    CytomatBusyError, CytomatTransferStationEmptyError, c10_error_register_map)
from pylabrobot.legacy.storage.cytomat.racks import cytomat_c2_tower_shaker_23mm_16
from pylabrobot.resources import Coordinate, Plate, PlateHolder, cor_96_wellplate_360uL_Fb

from .limits import within
from .messages import MessageLog, attach
from .plr import install_serial_seam

# Lab seconds for any command. A fetch takes 12 and the start 40, but at 200 times speed one real second is 200 of them.
LIMIT = 600

ASK_AGAIN = 0.1     # real seconds between two questions while the machine is busy, as in the driver

# mm. Body, and the centre of a plate on the transfer station seen from the front left corner: cytomat.md, sections 2 and 5
SIZE = (572, 511, 905)
HAND_OVER = (252.5, 616, 214)


class ShovelNotEmpty(RuntimeError):
    """A plate is on the shovel inside. Initialising now could throw it down, so a person has to look first."""


class ErrorNotCleared(RuntimeError):
    """The machine still reports an earlier error. Nothing was sent to it, so no plate has moved because of this call."""


class IncubatorControl:
    """One incubator with two towers, slots 1 to 32. The other methods work only after `start`.

    The task that calls them should take part in the clock (`await clock.join()`), as every task of an
    experiment does. Otherwise the clock may jump to the next sleeper as soon as the machine is done.
    """

    def __init__(self, name: str, address: str, clock, model: str = "C2C_450_LIN"):
        """`address` is a serial port ("COM4") or "socket://127.0.0.1:PORT", see machines.json."""
        self.name = name
        self.incubator: Incubator | None = None     # PyLabRobot's object, with its list of plates
        self._driver: CytomatBackend | None = None
        self._address, self._model, self._clock = address, model, clock
        self._line = asyncio.Lock()                 # the driver breaks if two tasks use it at once
        self._own_slot: dict[str, int] = {}
        self._climate: dict = {}
        self._talk = _Talk()
        self._state = "not connected"
        self._failed = False                        # `_state` tells of an error that nobody has cleared
        self._started = False                       # the last `start` went well

    # ---- start and stop

    async def start(self, plates: dict[int, str]) -> None:
        """Connect, and initialise the machine if it needs it. `plates`: what stands in which slot, {1: "P1"}.

        A machine that is initialised already is left as it is, so its shakers go on. A plate that this object has
        seen before, and that is not in `plates`, is outside: its slot stays reserved for it.

        ErrorNotCleared or ShovelNotEmpty: a person has to look first. The line stays open for `read_error` and
        `clear_error`; then call `start` again.
        """
        self._check(plates)
        async with self._line:
            first_error = self._state if self._failed else None
            await self._disconnect()
            self._build(plates)
            try:
                await self._do("starting", self._connect)
            except ErrorNotCleared:
                self._state = first_error or self._state        # it says also what we were doing
                raise
            except ShovelNotEmpty:
                raise
            except BaseException:
                await self._disconnect()        # the state keeps the error
                raise
            self._started = True

    async def stop(self) -> None:
        """Close the line. The machine itself goes on: it stays warm, and it finishes a move."""
        await self._disconnect()
        self._state, self._failed = "not connected", False

    async def _disconnect(self) -> None:
        driver, self._driver, self._started = self._driver, None, False
        if driver:
            await driver.stop()

    def _check(self, plates: dict[int, str]) -> None:
        for slot in plates:
            if slot not in range(1, 33):
                raise ValueError(f"{self.name}: there is no slot {slot}, only 1 to 32")
        names = list(plates.values())
        if double := {name for name in names if names.count(name) > 1}:
            raise ValueError(f"{self.name}: in two slots at once: {', '.join(sorted(double))}")

    def _build(self, plates: dict[int, str]) -> None:
        """New PyLabRobot objects at every start: an old driver can be stuck after a lost answer."""
        install_serial_seam()
        self._driver, self._talk = CytomatBackend(self._model, self._address), _Talk()
        attach(self._talk, self._driver.io)
        towers = [cytomat_c2_tower_shaker_23mm_16(f"{self.name}.tower{k}") for k in (1, 2)]
        x, y, z = HAND_OVER
        corner = Coordinate(x - 127.76 / 2, y - 85.48 / 2, z)       # PyLabRobot places the tray by its corner
        self.incubator = Incubator(self._driver, self.name, *SIZE, towers, corner)
        for slot, name in plates.items():
            self._site(slot).assign_child_resource(new_plate(name))
        outside = {name: slot for name, slot in self._own_slot.items() if name not in plates.values() and slot not in plates}
        self._own_slot = outside | {name: slot for slot, name in plates.items()}

    async def _connect(self) -> None:
        """Instead of PyLabRobot's `setup()`, which initialises at once, whatever is on the shovel."""
        await self._driver.connect()
        while (status := await self._driver.get_overview_register()).busy_bit_set:      # an earlier program left it so
            await asyncio.sleep(ASK_AGAIN)
        if status.error_register_set:
            raise ErrorNotCleared(f"{self.name}: the machine reports an error, {await self._error_in_words()}. It was not "
                                  "initialised. Look at it, call clear_error(), then start() again.")
        if status.handler_occupied:
            raise ShovelNotEmpty(f"{self.name}: a plate is on the shovel. The machine was not initialised.")
        if not (await self._driver.get_sensor_register()).TURNTABLE_INITIALIZED:
            await self._initialise()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")     # a reminder to set the towers in the maker's service software
            await self._driver.set_racks(self.incubator.racks)
        await self._read_climate()

    async def _initialise(self) -> None:
        try:
            await self._driver.initialize()     # the handler, then the shakers
        except TimeoutError as error:
            await self._wait_on(error)
            if await self._driver.get_installed_shakers():      # perhaps a second time; that does no harm
                await self._driver.send_action("ll", "vi", "", timeout=math.inf)

    # ---- plates

    async def fetch(self, plate: str) -> None:
        """Bring a plate from its slot to the hand-over spot."""
        async with self._line:
            self._check_started()
            site = self.incubator.get_site_by_plate_name(plate)     # an error if it is not inside
            await self._move(f"fetching {plate}", lambda: self._fetch(site.resource))

    async def _fetch(self, plate: Plate) -> None:
        tray = self.incubator.loading_tray
        if tray.resource and not (await self._driver.get_overview_register()).transfer_station_occupied:
            tray.resource.unassign()            # the arm has taken the last plate; nobody told PyLabRobot
        try:
            await self.incubator.fetch_plate_to_loading_tray(plate.name)
        except TimeoutError as error:
            await self._wait_on(error)
            self._now_at(plate, tray)

    async def store(self, plate: str) -> None:
        """Take the plate on the hand-over spot into its own old slot. A new plate gets the lowest free slot."""
        async with self._line:
            self._check_started()
            if slot := self.slot_of(plate):
                raise ValueError(f"{self.name}: {plate} is inside already, in slot {slot}")
            slot = self.slot_for(plate)
            await self._move(f"storing {plate}", lambda: self._store(plate, self._site(slot)))
            self._own_slot[plate] = slot

    async def _store(self, name: str, site: PlateHolder) -> None:
        tray = self.incubator.loading_tray
        if tray.resource is None or tray.resource.name != name:     # the arm brought it; nobody told PyLabRobot
            if tray.resource:
                tray.resource.unassign()
            tray.assign_child_resource(new_plate(name))
        plate = tray.resource
        try:
            await self.incubator.take_in_plate(site)
        except CytomatTransferStationEmptyError:
            plate.unassign()                    # the machine's sensor knows better than we do
            raise
        except TimeoutError as error:
            await self._wait_on(error)
            self._now_at(plate, site)

    def slots(self) -> dict[str, int]:
        """Every plate that is in a slot now, as PyLabRobot's list has it: {"P1": 1}."""
        if not self.incubator:
            return {}
        return {self._site(slot).resource.name: slot for slot in range(1, 33) if self._site(slot).resource}

    def slot_of(self, plate: str) -> int | None:
        """The slot where the plate is now; None if it is not in a slot."""
        return self.slots().get(plate)

    def slot_for(self, plate: str) -> int:
        """The slot that `store` would take. ValueError if the incubator is full."""
        inside = self.slots()
        free = [slot for slot in range(1, 33) if slot not in inside.values()]
        kept = [slot for name, slot in self._own_slot.items() if name not in inside and name != plate]
        if not free:
            raise ValueError(f"{self.name}: no free slot for {plate}")
        if self._own_slot.get(plate) in free:
            return self._own_slot[plate]
        return next((slot for slot in free if slot not in kept), free[0])

    def _site(self, slot: int) -> PlateHolder:
        """PyLabRobot's place for a slot of the machine: 1 to 16 are tower 1, 17 to 32 are tower 2."""
        tower, level = divmod(slot - 1, 16)
        return self.incubator.racks[tower].sites[level]

    @staticmethod
    def _now_at(plate: Plate, holder: PlateHolder) -> None:
        plate.unassign()
        holder.assign_child_resource(plate)

    # ---- after an error

    async def read_error(self) -> str | None:
        """What stands in the machine's error register, for example "02: MTP not loaded on handler shovel".
        None if there is no error. Reading does not clear it."""
        async with self._line:
            self._check_connected()
            return await within(self._clock, LIMIT, f"{self.name}: reading the error", self._error_in_words())

    async def clear_error(self) -> None:
        """Clear the machine's error register. Nothing moves, and the failed move is not repeated.

        First look where the plate is: afterwards the machine does not know any more that something went wrong.
        """
        async with self._line:
            self._check_connected()
            await within(self._clock, LIMIT, f"{self.name}: clearing the error", self._driver.reset_error_register())
            if self._failed:
                self._state, self._failed = "error cleared", False

    async def _error_in_words(self) -> str | None:
        code = await self._driver.send_command("ch", "be", "")      # `get_error_register` fails on an unknown code
        names = {error.value: str(c10_error_register_map.get(error, error.name)) for error in C10ErrorRegister}
        return None if code == "00" else f"{code}: {names.get(code, 'unknown to PyLabRobot')}"

    async def _look_first(self) -> None:
        """Is the machine free, and without an old error? The driver would report an old one as if this move had failed."""
        status = await self._driver.get_overview_register()
        if status.busy_bit_set:
            raise CytomatBusyError(f"{self.name}: still busy with an earlier command. Nothing was sent.")
        if status.error_register_set:
            raise ErrorNotCleared(f"{self.name}: the machine still reports an error, {await self._error_in_words()}. "
                                  "Nothing was sent. Look at it, then call clear_error().")

    # ---- questions

    async def climate(self) -> dict:
        """What the machine measures now: {"temperature": °C, "co2": %, "humidity": %}. Waits for a running move."""
        async with self._line:
            self._check_started()
            try:
                return dict(await self._limited("reading the climate", self._read_climate))
            except Exception as error:          # not a cancellation: a page that stops asking is no error
                if not self._failed:
                    self._note_failure("reading the climate", error)
                raise

    async def _read_climate(self) -> dict:
        self._climate = {"temperature": await self._driver.get_temperature(),
                         "co2": (await self._driver.get_co2()).actual_value,
                         "humidity": (await self._driver.get_humidity()).actual_value}
        return self._climate

    def state(self) -> dict:
        """For the screen. Asks nothing: temperature and CO2 are the last ones that were read."""
        return {"state": self._state, "last_messages": self._talk.lines(),
                "temperature": self._climate.get("temperature"), "co2": self._climate.get("co2")}

    # ---- helpers

    def _check_connected(self) -> None:
        if not self._driver:
            raise RuntimeError(f"{self.name}: not connected, call start() first")

    def _check_started(self) -> None:
        self._check_connected()
        if not self._started:
            raise RuntimeError(f"{self.name}: the last start() did not succeed, call start() again. {self._state}")

    async def _move(self, what: str, action) -> None:
        """`_do`, but only if the machine is ready for it. If not, an earlier error stays in `state`: it is the cause."""
        try:
            await self._limited(what, self._look_first)
        except BaseException as error:
            if not self._failed:
                self._note_failure(what, error)
            raise
        await self._do(what, action)

    async def _do(self, what: str, action) -> None:
        """Run `action()` with our time limit, and keep `state` right."""
        self._state = what
        try:
            await self._limited(what, action)
        except BaseException as error:
            self._note_failure(what, error)
            raise
        self._state, self._failed = "ready", False

    async def _limited(self, what: str, action):
        """`action()` with our time limit. If `stop` closes the line under it, the driver raises "cancelled", although
        nobody cancelled our caller. So the caller gets a ConnectionError."""
        async def unless_stopped():
            try:
                return await action()
            except BaseException as error:
                if self._driver:
                    raise
                raise ConnectionError(f"{self.name}: stopped while {what}") from error

        return await within(self._clock, LIMIT, f"{self.name}: {what}", unless_stopped())

    def _note_failure(self, what: str, error: BaseException) -> None:
        if not self._driver:
            return                  # `stop` was called, and it says "not connected"
        self._state, self._failed = f"error while {what}: {str(error) or type(error).__name__}", True

    async def _wait_on(self, error: TimeoutError) -> None:
        """The driver gives up after 60 real seconds (120 for a store, 300 for the start). If the clock was
        paused, the machine is still healthy: go on waiting for the same move. `within` guards the lab time.
        """
        if "did not complete task in time" not in str(error):
            raise error             # no answer at all: that is not a slow move
        await self._driver.wait_for_task_completion(timeout=math.inf)


class _Talk:
    """The last lines, without the repeated ones: the driver asks "ch:bs" ten times a second during a move."""

    def __init__(self):
        self._log = MessageLog(limit=12)        # one whole move
        self._asked, self._last = None, None

    def sent(self, text: str) -> None:
        self._asked = text

    def received(self, text: str) -> None:
        if (self._asked, text) != self._last:
            if self._asked:
                self._log.sent(self._asked)
            self._log.received(text)
        self._last, self._asked = (self._asked, text), None

    def lines(self) -> list[str]:
        """The newest at the end. A question without an answer yet is the last one."""
        return self._log.lines() + ([f"> {self._asked}"] if self._asked else [])


def new_plate(name: str) -> Plate:
    """A flat plate with 96 wells, 14 mm high: fits the 18 mm of a slot."""
    return cor_96_wellplate_360uL_Fb(name)
