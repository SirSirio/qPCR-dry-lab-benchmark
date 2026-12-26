"""The same MicroSpin mock, but it tells the lab clock when it is working."""
import asyncio, json, sys
from pylabrobot.legacy.centrifuge.highres.mock_server import MicroSpinMockServer
from proto_clock import Clock
class Timed(MicroSpinMockServer):
    async def _dispatch(self, canonical, args, cmd_id):
        await self.clock.call("busy")
        try: return await super()._dispatch(canonical, args, cmd_id)
        finally: await self.clock.call("idle")
async def main(rate, clock_port):
    m = Timed(port=0); m.motion_dwell["spin_seconds_per_real_second"] = 1 / rate
    m.clock = await Clock.join(clock_port, "microspin", op=None)
    async with m: print(json.dumps({"ready": "microspin", "port": m.port}), flush=True); await asyncio.Event().wait()
asyncio.run(main(float(sys.argv[1]), int(sys.argv[2])))
