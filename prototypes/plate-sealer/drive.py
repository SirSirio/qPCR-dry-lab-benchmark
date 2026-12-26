"""Runs the unmodified PyLabRobot a4S driver against the stand-in. usage: drive.py SCENARIO"""
import sys, os, asyncio, types, subprocess, json, time, logging
H = os.path.dirname(os.path.abspath(__file__)); sys.path.append(os.path.join(H, "../../cytomat/pydeps"))
import serial, serial.tools.list_ports, pylabrobot, pylabrobot.io.serial as ps
ps.serial = types.SimpleNamespace(Serial=lambda port, **k: serial.serial_for_url(port, **k), SerialException=serial.SerialException, tools=serial.tools)
from pylabrobot.azenta.a4s import A4S
logging.disable(50); T0 = time.time()
async def step(name, co, limit=60):
    t = time.time()
    try: r = await asyncio.wait_for(co, limit); r = "ok" if r is None else f"ok T={r.current_temperature} {r.system_status.name} err={r.error_code} warn={r.warning_code} open={r.sensor_status.shuttle_open_sensor} closed={r.sensor_status.shuttle_close_sensor} roll={r.sensor_status.seal_roll_sensor}" if hasattr(r, "system_status") else repr(r)
    except asyncio.TimeoutError as e: r = f"TimeoutError: {e}" if str(e) else f"STILL WAITING after {limit} s (cancelled by the test)"
    except BaseException as e: r = f"{type(e).__name__}: {e}"
    print(f"  {name:32s} {time.time()-t:6.1f} s  {r}", flush=True)
def mock(*a):
    p = subprocess.Popen([sys.executable, "-I", os.path.join(H, "a4s_mock.py"), *a], stdout=subprocess.PIPE, text=True); return p, json.loads(p.stdout.readline())["port"]
async def main(sc):
    fault = {"healthy": "", "float": "", "stale": "", "manual": "", "kill": "", "lowtemp": "", "range": "", "phase": ""}.get(sc, sc)
    speed = "1"
    a = ["--speed", speed, "--fault", fault, "--log", os.path.join(H, f"log_{sc}.txt")] + (["--manual-format"] if sc == "manual" else [])
    p, port = mock(*a); s = A4S(port=f"socket://127.0.0.1:{port}")
    print(f"== {sc}  (pylabrobot {os.path.relpath(pylabrobot.__file__, os.path.expanduser('~')) if 'plr-upstream' in pylabrobot.__file__ else 'installed'})")
    try:
        await step("setup()", s.setup(), 45)
        if sc == "hard_error": await step("system_reset()", s.system_reset()); await step("stop()", s.stop()); print("   port still open:", s.io._ser.is_open); return
        if sc == "manual":
            for i in range(4): await step("request_status()", s.request_status(), 15)
            return
        if sc == "phase":
            for i in range(6): await step("request_status()", s.request_status(), 15)
            return
        if sc == "stale":
            await asyncio.sleep(20); t = s.request_status(); await step("set_temperature(60) after 20 s idle", s.set_temperature(60), 60)
            await step("close()", s.close()); await asyncio.sleep(25); await step("open()", s.open()); await step("request_status() at once", s.request_status()); return
        if sc == "range":
            await step("send_command DT=0200", s.send_command("*00DT=0200zz!")); await step("set_time(20)", s.set_time(20)); await step("set_time(0)", s.set_time(0)); await step("set_temperature(210)", s.set_temperature(210)); return
        if sc == "busy":
            await step("close()", s.close(), 50); return
        await step("close()", s.close(), 50)
        if sc == "tray_jam": await step("open() after the error", s.open()); await step("system_reset()", s.system_reset()); await step("open()", s.open()); return
        if sc == "power_saving":
            await step("set_temperature(60)", s.set_temperature(60)); await asyncio.sleep(45); t = time.time()
            await step("set_temperature(60) again", s.set_temperature(60)); m = await s.read_message(); print("   next frame the driver reads:", m.strip()[:60]); return
        if sc == "heater_weak": s_ = s; await step("_wait 60 s of the 300 s", s.set_temperature(170), 60); await step("request_status()", s.request_status()); return
        await step("open()", s.open()); 
        if sc == "float": await step("seal(60, 2.0)", s.seal(60, 2.0)); await step("seal(60, 2.5)", s.seal(60, 2.5)); await step("seal(60, 2)", s.seal(60, 2)); return
        if sc == "kill":
            await step("set_temperature(60)", s.set_temperature(60))
            j = asyncio.create_task(step("seal(60, 2), process killed", s.seal(60, 2))); await asyncio.sleep(3); p.kill(); await j; await step("stop()", s.stop()); return
        await step("seal(60, 2)", s.seal(60, 2)); await step("request_status()", s.request_status())
        await step("stop()", s.stop()); print("   port still open:", s.io._ser.is_open)
    finally: p.kill()
asyncio.run(main(sys.argv[1]))
