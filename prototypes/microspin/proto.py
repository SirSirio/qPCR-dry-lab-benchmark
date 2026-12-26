"""Throwaway proof: a SUBCLASS of the shipped mock can carry rotor physics and faults.
Unmodified driver, real TCP. SPEED = simulated seconds per real second."""
import asyncio, math, time, warnings, logging
from dataclasses import dataclass, field
from pylabrobot.legacy.centrifuge import MicroSpin
from pylabrobot.legacy.centrifuge.highres import mock_server as ms
warnings.simplefilter('ignore'); logging.disable(50)
K=1.12*119.78/1e6
rpm_of=lambda g: math.sqrt(g/K)
@dataclass
class State(ms.MockState):
  rpm: float=0.0
  mass_g: dict=field(default_factory=lambda:{1:0.0,2:0.0})
  faults: set=field(default_factory=set)
class Mock(ms.MicroSpinMockServer):
  SPEED=60.0; ACC=65.0; DEC=32.5; TICK=1.0   # rpm/s at 100 %: placeholders
  async def simsleep(self,s): await asyncio.sleep(s/self.SPEED)
  async def coast(self,rate):
    s=self.state
    while s.rpm>0: s.rpm=max(0,s.rpm-rate*self.TICK); await self.simsleep(self.TICK)
    if 'rotor_stop_not_detected' not in s.faults: s.spindle_settled.set()
  async def _h_spin(self,args,cid):
    s=self.state; g,a,d,t=(int(x) for x in args)
    self._require_not_aborted(); self._require_homed()
    if 'door_blocked' in s.faults: raise ms._MockError('SIM: door did not close',code=9001)
    s.door_position=-258; s.at_bucket=None; s.spindle_settled.clear()
    async def run():
      top=rpm_of(g); imb=abs(s.mass_g[1]-s.mass_g[2])
      while s.rpm<top:
        s.rpm=min(top,s.rpm+self.ACC*a/100*self.TICK); await self.simsleep(self.TICK)
        if imb>75 and s.rpm>400: raise ms._MockError(f'SIM: imbalance',code=9002)
      await self.simsleep(t)
    s.current_motion=asyncio.create_task(run())
    try: await s.current_motion
    except asyncio.CancelledError:
      s.homed=s.homed; asyncio.create_task(self.coast(self.DEC)); raise ms._MockAborted()
    except ms._MockError:
      s.homed=False; asyncio.create_task(self.coast(self.DEC)); raise
    await self.coast(self.DEC*d/100)
    if 'rotor_stop_not_detected' in s.faults: await asyncio.Event().wait()   # no OK! ever
    return []
  # REQUIRED: the parent dispatches through a dict of functions, not through methods
  _handlers={**ms.MicroSpinMockServer._handlers,'spin':_h_spin}
async def step(name,coro):
  t=time.monotonic()
  try: r=repr(await coro)
  except BaseException as e: r=f"{type(e).__name__}: {str(e)[:150]!r}"
  print(f"  {name}: {r} [{(time.monotonic()-t)*Mock.SPEED:.0f} simulated s]")
async def dev(srv): 
  c=MicroSpin('m',host=srv.host,port=srv.port,timeout=2); await c.setup(); return c
async def main():
  class Naive(ms.MicroSpinMockServer):
    async def _h_spin(self,a,c): raise ms._MockError('override reached')
  async with Naive() as s:
    c=await dev(s); await c.backend.home(); print('0. naive override without _handlers'); await step('spin',c.spin(g=200,duration=1))
  print('1. healthy, two balanced plates')
  async with Mock(state=State(mass_g={1:200,2:198})) as s:
    c=await dev(s); await c.backend.home(); await step('spin 300 g 300 s, brake 50 %',c.spin(g=300,duration=300))
    print('2. client cancelled, new client asks status while the rotor is still turning')
    t=asyncio.create_task(c.spin(g=1000,duration=300)); await asyncio.sleep(3); t.cancel(); await asyncio.gather(t,return_exceptions=True)
    c2=await dev(s); print('  rotor rpm in mock',round(s.state.rpm)); await step('reset on new object',c2.backend.reset(settle_timeout=20)); print('  rotor rpm',s.state.rpm)
  print('3. imbalance: one filled plate, empty partner')
  async with Mock(state=State(mass_g={1:200,2:0})) as s:
    c=await dev(s); await c.backend.home(); await step('spin',c.spin(g=300,duration=300)); await step('homed?',c.backend.is_homed()); await step('go_to_bucket1',c.go_to_bucket1())
  print('4. rotor stop not detected')
  async with Mock(state=State(faults={'rotor_stop_not_detected'})) as s:
    c=await dev(s); await c.backend.home(); await step('spin with own deadline',asyncio.wait_for(c.spin(g=20,duration=10),2)); print('  rotor rpm',s.state.rpm)
asyncio.run(main())
