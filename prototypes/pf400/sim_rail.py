import asyncio, json, sys, copy
import pylabrobot
from pylabrobot.brooks.precise_flex import *
from pylabrobot.brooks.precise_flex.device import RECORDING_PF400
from pylabrobot.resources import Coordinate
cfg=json.load(open(RECORDING_PF400)); cfg["rail"]={"soft_limit_range":[-500,500],"hard_limit_range":[-505,505],"max_speed":750.0,"max_acceleration":1000.0,"max_deceleration":1000.0}
p=sys.argv[1]; json.dump(cfg,open(p,"w"))
async def tryit(label, coro):
  try: print("OK  ",label,"->",await coro)
  except BaseException as e: print("FAIL",label,"->",type(e).__name__+":",str(e)[:200])
async def main():
  d=PreciseFlex400(simulation=True, declared_configuration_json=p); await d.setup()
  print("rail:", d.rail, d.driver.configuration.rail)
  await tryit("move_to_location no rail", d.arm.move_to_location(Coordinate(500,0,150),0))
  await tryit("move_to_location rail=200", d.arm.move_to_location(Coordinate(700,0,150),0,rail_position=200))
  await tryit("rail.move_rail(200)", d.rail.move_rail(200))
  await tryit("move_to_joint_state RAIL=200", d.arm.move_to_joint_state({PreciseFlexAxis.RAIL:200.0}))
  await tryit("pose", d.arm.request_gripper_pose())
  await tryit("device location", asyncio.sleep(0, d.location))
  await tryit("base plate abs", asyncio.sleep(0, d.base_plate.get_location_wrt(d)))
  js={PreciseFlexAxis.BASE:200.,PreciseFlexAxis.SHOULDER:-30.,PreciseFlexAxis.ELBOW:90.,PreciseFlexAxis.WRIST:-60.}
  # bypass the simulator's send_command wall for GraspData only, to show what comes next
  async def fake(cmd,**k): print("   wire:",cmd); return "0"
  d.driver.send_command=fake
  await tryit("pick_up_at_joint_state on rail", d.arm.pick_up_at_joint_state(js,85.5))
  await tryit("drop_at_joint_state on rail", d.arm.drop_at_joint_state(js,85.5))
asyncio.run(main())
