"""Two weeks, four plates, one centrifuge, the real driver. How long does it take, and how exact is it?"""
import asyncio, os, sys, time
from pylabrobot.legacy.centrifuge.highres.microspin_backend import MicroSpinBackend
from proto_clock import Clock
from proto_supervisor import die_together, start, stop
H = 3600.0
async def plate(n, port, spin, lock, log):
    c = await Clock.join(port, f"plate-{n}")
    for half_day in range(28):
        await c.sleep_until(half_day * 12 * H + n * H)            # plates are one hour apart
        log.append(("look", n, await c.now() - half_day * 12 * H - n * H))
        if half_day % 6 == 5:                                     # medium exchange every third day
            async with lock:
                t = await c.now(); await spin.spin(300, 300); log.append(("spin", n, await c.now() - t))
    await c.leave()
async def run(clock_port, spin_port):
    spin, log = MicroSpinBackend("127.0.0.1", spin_port), []; await spin.setup(); await spin.home()
    watch = await Clock.join(clock_port, "watch", op=None); lock = asyncio.Lock()
    # all tasks must join before the first one sleeps, or the clock jumps without the others
    gate = await Clock.join(clock_port, "gate"); jobs = [asyncio.create_task(plate(n, clock_port, spin, lock, log)) for n in range(4)]
    await asyncio.sleep(0.2); await gate.leave(); await asyncio.gather(*jobs)
    end = await watch.call("now"); await spin.stop(); return log, end
die_together()
for rate in map(float, sys.argv[2:]):
    err = os.path.join(sys.argv[1], "time.log"); clock, cp = start("proto_clock.py", rate, log=err); mach, mp = start("proto_timed_machine.py", rate, cp, log=err)
    t = time.perf_counter()
    try: log, end = asyncio.run(run(cp, mp))
    finally: stop(mach, clock)
    late = [x for k, _, x in log if k == "look"][1:]; spins = [x for k, _, x in log if k == "spin"]
    print(f"rate {rate:6.0f}: {end['now']/86400:.2f} days in {time.perf_counter()-t:5.1f} s real; {100*end['jumped']/end['now']:.2f} % jumped; "
          f"{len(spins)} spins of 300 s measured {min(spins):.0f}..{max(spins):.0f} s; wake-ups after the first late by up to {max(late):.1f} s", flush=True)
