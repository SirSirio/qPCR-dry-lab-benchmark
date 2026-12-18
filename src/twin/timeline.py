"""The run's own time, and its record.

`SimClock` is the robot's time: it moves forward only by the simulated duration of what the arm
does (a 5 mm segment, opening the jaws), never by wall time. So the speed slider changes how fast
the run is shown, not how long the run takes on the robot.

`Timeline` keeps every event of a run, stamped with that clock. With a path it also writes each
event as one JSON line as it happens, so a run that crashes still leaves its record:
`runs/<YYYYmmdd-HHMMSS>/timeline.jsonl`.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional


class SimClock:
    def __init__(self) -> None:
        self.now = 0.0

    def advance(self, dt: float) -> None:
        if dt < 0:
            raise ValueError(f"the clock cannot go back ({dt} s)")
        self.now += dt


class Timeline:
    def __init__(self, path: Optional[Path], clock: Optional[SimClock] = None,
                 run_id: str = "") -> None:
        self.path = path
        self.clock = clock
        self.run_id = run_id or (path.parent.name if path is not None else "in-memory")
        self.events: list[dict] = []
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)

    @classmethod
    def for_run(cls, clock: SimClock, root: Path = Path("runs")) -> "Timeline":
        """A timeline in a new folder named after the start time; `-2`, `-3`... if that is taken."""
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        folder, n = root / stamp, 1
        while folder.exists():
            n += 1
            folder = root / f"{stamp}-{n}"
        folder.mkdir(parents=True)
        return cls(folder / "timeline.jsonl", clock=clock, run_id=folder.name)

    def record(self, kind: str, **fields) -> dict:
        t = self.clock.now if self.clock is not None else 0.0
        event = {"type": kind, "t": t, "run_id": self.run_id, **fields}
        event = json.loads(json.dumps(event, default=str))   # what is kept is what is written
        self.events.append(event)
        if self.path is not None:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
        return event
