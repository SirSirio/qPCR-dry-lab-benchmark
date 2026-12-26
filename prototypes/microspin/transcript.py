"""mock as a separate process <- logging TCP proxy <- real unmodified driver"""
import asyncio, subprocess, sys, time, warnings
from pylabrobot.legacy.centrifuge import MicroSpin
MOCK=10001; PROXY=10002; T0=time.monotonic(); quiet=False
def log(tag,b):
  for l in b.decode('ascii','replace').splitlines():
    if not quiet: print(f"{time.monotonic()-T0:7.3f} {tag} {l}")
async def pipe(r,w,tag):
  try:
    while (d:=await r.read(4096)):
      log(tag,d); w.write(d); await w.drain()
  except Exception: pass
  finally:
    w.close()
async def client(r,w):
  mr,mw=await asyncio.open_connection('127.0.0.1',MOCK)
  await asyncio.gather(pipe(r,mw,'>>>'),pipe(mr,w,'<<<'))
async def step(name,coro):
  print(f"--- {name}")
  t=time.monotonic()
  try: res=await coro; print(f"    returned {res!r} after {time.monotonic()-t:.2f} s")
  except BaseException as e: print(f"    raised {type(e).__module__}.{type(e).__name__}: {str(e)[:200]!r} after {time.monotonic()-t:.2f} s")
async def main():
  p=subprocess.Popen([sys.executable,'-u','-m','pylabrobot.legacy.centrifuge.highres.mock_server','--port',str(MOCK)],stdout=subprocess.PIPE,text=True)
  print('mock pid',p.pid, p.stdout.readline().strip())
  srv=await asyncio.start_server(client,'127.0.0.1',PROXY)
  cf=MicroSpin('microspin',host='127.0.0.1',port=PROXY); b=cf.backend
  try:
    await step('setup',cf.setup())
    await step('is_homed (power-on)',b.is_homed())
    await step('spin before homing',cf.spin(g=200,duration=300))
    await step('home',b.home())
    await step('is_homed',b.is_homed())
    await step('request_status',b.request_status())
    await step('request_version',b.request_version())
    await step('go_to_bucket1',cf.go_to_bucket1())
    await step('request_status (door open)',b.request_status())
    await step('go_to_bucket2',cf.go_to_bucket2())
    await step('spin 200 g 300 s',cf.spin(g=200,duration=300,acceleration=0.5,deceleration=0.5))
    await step('request_status',b.request_status())
    # abort from a second connection while the first one is blocked in spin
    cf2=MicroSpin('second',host='127.0.0.1',port=PROXY); await cf2.setup()
    async def spinning(): await step('spin 1000 g 600 s (first connection)',cf.spin(g=1000,duration=600))
    t=asyncio.create_task(spinning()); await asyncio.sleep(0.5)
    await step('abort from a second connection',cf2.backend.abort()); await t
    await step('home while latched',b.home())
    await step('clear_button_abort',b.clear_button_abort())
    await step('is_homed after abort',b.is_homed())
    await step('reset',b.reset())
    await step('request_errors',b.request_errors())
    await step('errors 0',b.request_errors(0))
    await step('unknown raw command lockdoor',b.send_command('lockdoor'))
    await step('raw open 3',b.send_command('open 3'))
    await step('raw disconnect',b.send_command('disconnect'))
    await step('whoami',b.send_command('whoami'))
    # client-side cancel in a spin on ONE connection, then abort on the same one
    t=asyncio.create_task(cf.spin(g=1000,duration=1000)); await asyncio.sleep(0.5); t.cancel()
    await asyncio.gather(t,return_exceptions=True); print('--- spin task cancelled on the client, then:')
    await step('abort on the same connection',b.abort())
    await step('go_to_bucket1 while latched',cf.go_to_bucket1()); print('    front end at_bucket:',cf.at_bucket)
    await step('reset',b.reset())
    # kill server in the middle of a spin
    t=asyncio.create_task(step('spin, mock process killed after 0.5 s',cf.spin(g=1000,duration=600))); await asyncio.sleep(0.5); p.kill(); await t
    await step('is_homed after kill',b.is_homed())
    await step('stop',cf.stop())
  finally:
    p.kill(); srv.close()
warnings.simplefilter('ignore'); asyncio.run(main())
