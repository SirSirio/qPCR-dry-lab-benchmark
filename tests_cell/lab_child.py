"""A control program of its own, for the test that kills it: moves P1 to the centrifuge."""

import asyncio

from src.cell.control.lab import Lab
from src.cell.net import announce, read_secret


async def main() -> None:
    wanted = read_secret()
    announce("control program", 0)
    lab = await Lab.connect(**wanted)
    await lab.move("P1", "centrifuge.bucket1")


if __name__ == "__main__":
    asyncio.run(main())
