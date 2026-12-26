"""Can the unmodified driver abort / recover? Fast timeouts, mock in-process but over real TCP."""
import asyncio, time, warnings, logging
from pylabrobot.legacy.centrifuge import MicroSpin
from pylabrobot.legacy.centrifuge.highres.mock_server import MicroSpinMockServer
warnings.simplefilter('ignore'); logging.disable(50)
seen=[]
class Rec(MicroSpinMockServer):
  async def _serve_command(self,l,w):
    seen.append(l); await super()._serve_command(l,w)
async def step(name,coro):
  t=time.monotonic(); seen.clear()
  try: r=repr(await coro)
  except BaseException as e: r=f"raised {type(e).__name__}: {str(e)[:110]}"
  print(f"  {name}: {r}  [{time.monotonic()-t:.2f} s] server received {seen}")
async def main():
  print('A. second task calls abort() while spin() runs, same object')
  async with Rec() as s:
    cf=MicroSpin('a',host=s.host,port=s.port); await cf.setup(); b=cf.backend; await b.home()
    s.motion_dwell['spin_seconds_per_real_second']=0.01
    t=asyncio.create_task(cf.spin(g=500,duration=300)); await asyncio.sleep(.2)
    await step('abort',b.abort()); await t
  print('B. stop() while spin() runs')
  async with Rec() as s:
    cf=MicroSpin('b',host=s.host,port=s.port); await cf.setup(); await cf.backend.home()
    s.motion_dwell['spin_seconds_per_real_second']=0.01
    t=asyncio.create_task(cf.spin(g=500,duration=300)); await asyncio.sleep(.2)
    await step('stop',cf.stop()); print('  spin result:',(await asyncio.gather(t,return_exceptions=True)))
  print('C. built-in low-g fault: spin returns OK, status hangs; reset on same object')
  async with Rec() as s:
    cf=MicroSpin('c',host=s.host,port=s.port,timeout=1); await cf.setup(); b=cf.backend; await b.home()
    s.state.simulate_low_g_hang=True
    await step('spin 20 g',cf.spin(g=20,duration=10))
    await step('status',b.request_status())
    await step('is_homed',b.is_homed())
    await step('reset',b.reset(abort_timeout=2,settle_timeout=2))
    await step('stop+setup',b.stop()); await b.setup()
    await step('reset after reconnect, same object',b.reset(abort_timeout=2,settle_timeout=2))
    cf2=MicroSpin('c2',host=s.host,port=s.port,timeout=1); await cf2.setup()
    await step('reset on a NEW object',cf2.backend.reset(abort_timeout=2,settle_timeout=2))
    s.state.simulate_low_g_hang=False
    cf3=MicroSpin('c3',host=s.host,port=s.port,timeout=1); await cf3.setup()
    await step('fault switched off, status only',cf3.backend.request_status())
    cf4=MicroSpin('c4',host=s.host,port=s.port,timeout=1); await cf4.setup()
    await step('fault switched off, home',cf4.backend.home())
    await step('then status',cf4.backend.request_status())
  print('D. realistic stuck rotor: spin never answers')
  async with Rec() as s:
    s.motion_dwell['spin_seconds_per_real_second']=1.0
    cf=MicroSpin('d',host=s.host,port=s.port,timeout=1); await cf.setup(); b=cf.backend; await b.home()
    await step('spin (raw, 2 s timeout)',b.send_command('spin 500 50 50 500',timeout=2))
    await step('abort same object',b.abort(timeout=2))
    await step('reset same object',b.reset(abort_timeout=2,settle_timeout=2))
    cf2=MicroSpin('d2',host=s.host,port=s.port,timeout=1); await cf2.setup()
    await step('reset NEW object',cf2.backend.reset(abort_timeout=2,settle_timeout=2))
    await step('old object is_homed',b.is_homed())
  print('E. illegal physical sequences the mock accepts')
  async with Rec() as s:
    cf=MicroSpin('e',host=s.host,port=s.port,timeout=5); await cf.setup(); b=cf.backend; await b.home()
    await step('open 1',cf.go_to_bucket1()); print('  mock at_bucket',s.state.at_bucket)
    await step('home with door open',b.home())
    s.motion_dwell['spin_seconds_per_real_second']=0.01
    t=asyncio.create_task(cf.spin(g=3000,duration=100)); await asyncio.sleep(.2)
    cf2=MicroSpin('e2',host=s.host,port=s.port,timeout=5); await cf2.setup()
    await step('open 1 from 2nd client while spinning',cf2.go_to_bucket1()); print('  mock spinning',s.state.spinning,'door',s.state.door_position)
    await t
asyncio.run(main())
