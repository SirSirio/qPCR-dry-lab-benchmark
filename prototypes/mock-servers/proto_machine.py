"""One process = one machine. Runs PyLabRobot's own MicroSpinMockServer, unchanged, at `rate` x real time."""
import asyncio, json, sys
from pylabrobot.legacy.centrifuge.highres.mock_server import MicroSpinMockServer

async def main(rate: float) -> None:
    server = MicroSpinMockServer(host="127.0.0.1", port=0)
    server.motion_dwell["spin_seconds_per_real_second"] = 1.0 / rate
    async with server:
        print(json.dumps({"ready": "microspin", "port": server.port}), flush=True)
        await asyncio.Event().wait()

asyncio.run(main(float(sys.argv[1])))
