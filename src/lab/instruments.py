"""Simulated instruments that PyLabRobot does not ship a simulator for."""

from pylabrobot.legacy.sealing.backend import SealerBackend


class SimulatedSealerBackend(SealerBackend):
    """A plate sealer that does nothing but remember what it was asked to do.

    Each call appends `(method_name, kwargs)` to `calls`. It prints nothing: the run log written by
    a later phase is the record of a run, not this backend's console output.
    """

    def __init__(self, temperature: float = 170.0):
        super().__init__()
        self.calls: list[tuple[str, dict]] = []
        self._temperature = float(temperature)

    async def setup(self):
        self.calls.append(("setup", {}))

    async def stop(self):
        self.calls.append(("stop", {}))

    async def seal(self, temperature: int, duration: float):
        self.calls.append(("seal", {"temperature": temperature, "duration": duration}))

    async def open(self):
        self.calls.append(("open", {}))

    async def close(self):
        self.calls.append(("close", {}))

    async def set_temperature(self, temperature: float):
        self.calls.append(("set_temperature", {"temperature": temperature}))
        self._temperature = float(temperature)

    async def get_temperature(self) -> float:
        self.calls.append(("get_temperature", {}))
        return self._temperature
