"""The controlling program: the installed, unmodified MicroSpin driver against a separate process."""
import asyncio, json, os, sys, tempfile, time
from pylabrobot.legacy.centrifuge.highres.microspin_backend import MicroSpinBackend, MicroSpinError
from proto_supervisor import die_together, start, stop

RATE = 200                       # simulated seconds per real second
SPIN = dict(g=300, duration=300) # simulated seconds
CASES = {
    "healthy": [],
    "loud": [{"id": "abort-button-pressed", "match": "^spin", "effect": "press_abort_after", "seconds": 0.5}],
    "silent": [{"id": "rotor-too-slow", "match": "^spin", "effect": "request", "send": "spin 30 50 50 5"}],
    "no answer": [{"id": "stop-never-reported", "match": "^spin", "effect": "drop_terminator"}],
    "connection cut": [{"id": "cable-pulled", "match": "^spin", "effect": "cut_after", "seconds": 0.5}],
}
T0 = time.perf_counter()
def say(text): print(f"  {time.perf_counter() - T0:6.2f} s  {text}", flush=True)

async def ask(spin, question):
    try: return await asyncio.wait_for(getattr(spin, question)(), 1.0)
    except Exception as e: return f"{type(e).__name__}: {str(e)[:60]}"

async def run(port):
    spin = MicroSpinBackend(host="127.0.0.1", port=port)        # a real machine: only host and port change
    await spin.setup(); await spin.home(); await spin.go_to_bucket1()
    t = time.perf_counter()
    budget = (SPIN["duration"] + 120) / RATE + 1.0               # simulated budget plus real slack
    try:
        await asyncio.wait_for(spin.spin(**SPIN), budget)
        lasted = (time.perf_counter() - t) * RATE
        say(f"spin: driver reports success after {lasted:.0f} simulated s")
        if lasted < SPIN["duration"]: say(f"NOTICED: asked for {SPIN['duration']} s at speed. Success is not believable")
    except MicroSpinError as e:
        say(f"spin: {type(e).__name__}: {str(e).splitlines()[0]}")
        say(f"homed? {await ask(spin, 'is_homed')}   reset -> {await spin.reset()}")
        await spin.spin(**SPIN); say("spin again after reset: success")
    except (asyncio.TimeoutError, ConnectionError, OSError) as e:
        say(f"spin: {type(e).__name__} {e}. Is the plate spun or not? Do not resend: ask")
        say(f"same link:             homed? {await ask(spin, 'is_homed')}")
        await spin.stop(); await spin.setup()
        say(f"same object, new link: homed? {await ask(spin, 'is_homed')}")
        await spin.stop(); spin = MicroSpinBackend(host="127.0.0.1", port=port); await spin.setup()
        say(f"new object, new link:  homed? {await ask(spin, 'is_homed')}   status {await ask(spin, 'request_status')}")
    await spin.stop()

def main():
    die_together()
    with tempfile.TemporaryDirectory(dir=sys.argv[1]) as d:
        for name, plan in CASES.items():
            print(name.upper()); sealed = os.path.join(d, "sealed.jsonl"); open(sealed, "w").close()
            json.dump(plan, open(os.path.join(d, "plan.json"), "w"))
            machine, mport = start("proto_machine.py", RATE, log=os.path.join(d, "machine.log"))
            proxy, pport = start("proto_proxy.py", mport, os.path.join(d, "plan.json"), sealed, log=os.path.join(d, "proxy.log"))
            try: asyncio.run(run(pport))
            finally: stop(proxy, machine)
            for line in open(sealed): print("   REVEAL  ", line.strip())
    print("all processes stopped")

if __name__ == "__main__": main()
