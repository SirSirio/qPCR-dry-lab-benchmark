"""What PyLabRobot writes into its log while a script runs, kept until the page asks. story.py makes plain sentences of it."""

import logging
from typing import List


class Said(logging.Handler):
    """Add it to the logger "pylabrobot". `take` gives the lines that came since the last time."""

    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.lines: List[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(record.getMessage())

    def take(self) -> List[str]:
        lines, self.lines = self.lines, []
        return lines
