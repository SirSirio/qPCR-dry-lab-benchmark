import asyncio,subprocess,sys,json,time,types,logging
import serial,serial.tools.list_ports,pylabrobot.io.serial as ps
ps.serial=types.SimpleNamespace(Serial=lambda port,**kw: serial.serial_for_url(port,**kw),SerialException=serial.SerialException,tools=serial.tools)
from pylabrobot.azenta.fluidx import FluidXIntelliXcap96,FluidXError
T0=time.time()
def say(*a): print(f"{time.time()-T0:6.1f} s ",*a,flush=True)
async def step(n,c):
    t=time.time()
    try: r=await c; say(f"{n}: OK {'' if r is None else r} ({time.time()-t:.1f} s)")
    except Exception as e: say(f"{n}: {type(e).__name__} code={getattr(e,'error_code',None)} recoverable={getattr(e,'recoverable',None)} | {str(e)[:230]} ({time.time()-t:.1f} s)")
async def main(f,speed="20"):
    speed="1" if f=="cycle" else "4" if f in("silent-cable","link-cut") else speed
    p=subprocess.Popen([sys.executable,"ixc_mock.py",f,speed],stdout=subprocess.PIPE,text=True); port=json.loads(p.stdout.readline())["port"]
    print("=====",f); d=FluidXIntelliXcap96(port=f"socket://127.0.0.1:{port}")
    await step("setup",d.setup())
    if f=="healthy":
        for n in("request_firmware_versions","request_cartridge_info","request_profile","caps_on_pins","open_tray","close_tray","decap","request_status","caps_on_pins","open_tray","close_tray","decap","recap","recap"): await step(n,getattr(d,n)())
    elif f=="estop-at-connect": pass
    elif f=="cycle": await step("decap",d.decap()); await step("open_tray",d.open_tray()); await step("close_tray",d.close_tray()); await step("recap",d.recap()); await step("open_tray",d.open_tray())
    elif f=="cap-left-silent":
        await step("detection off",d.set_error_detection_enabled(False)); await step("decap",d.decap()); await step("retry_decap",d.retry_decap())
    elif f in("silent-cable","link-cut"):
        await step("decap",d.decap(timeout=12)); await step("request_status",d.request_status()); await step("stop",d.stop())
        d=FluidXIntelliXcap96(port=f"socket://127.0.0.1:{port}"); await step("new object, setup",d.setup()); 
        if f=="link-cut": await step("request_status",d.request_status()); await step("recap",d.recap())
    else:
        await step("decap",d.decap())
        if f.startswith("recap"): await step("recap",d.recap()); await step("caps_on_pins",d.caps_on_pins()); await step("open_tray (auto_recover)",d.open_tray())
        elif f=="cap-left-loud": await step("open_tray",d.open_tray()); await step("reset_error",d.reset_error()); await step("request_status",d.request_status())
        else: await step("next call, open_tray",d.open_tray())
    try: await asyncio.wait_for(d.stop(),3)
    except Exception as e: say("stop",type(e).__name__,e)
    p.kill(); out=p.stdout.read(); 
    if "-v" in sys.argv: print(out)
for f in [a for a in sys.argv[1:] if a!="-v"]: asyncio.run(main(f))
