"""The first PyLabRobot program: home the centrifuge, then spin it once."""
import asyncio
import sys

from pylabrobot.legacy.centrifuge import MicroSpin

sys.path.append(".")        # so that Python finds our own code; start this file from the main folder
from src.cell.referee.small_lab import small_lab


async def main(lab):
    # "host" and "port" say where the machine is. A real MicroSpin has an address like 192.168.127.60, port 1000.
    centrifuge = MicroSpin("centrifuge", host=lab.host, port=lab.port)
    await centrifuge.setup()                    # only opens the connection, nothing moves
    print(lab.clock(), f" connected to port {lab.port}")
    await centrifuge.backend.home()             # the machine looks for its zero position
    print(lab.clock(), " homed")
    await centrifuge.spin(g=300, duration=60)   # 60 s at full speed; "await" waits until the rotor stands still
    print(lab.clock(), " spun at 300 g for 60 s, plus the time to speed up and to brake")
    await centrifuge.stop()                     # closes the connection
    print(lab.clock(), " bye")


with small_lab("microspin") as lab:             # starts a pretend centrifuge; its time runs 30 times faster
    asyncio.run(main(lab))
