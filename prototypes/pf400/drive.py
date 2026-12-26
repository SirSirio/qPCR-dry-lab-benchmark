import asyncio,sys,time,warnings,logging; warnings.simplefilter("ignore"); logging.disable(50)
import pylabrobot
from pylabrobot.brooks.precise_flex import *
from pylabrobot.brooks.precise_flex.kinematics import PreciseFlexAxis as A
from pylabrobot.resources import Coordinate
PORT=int(sys.argv[1]); RAIL="rail" in sys.argv
async def show(n,co):
    t=time.time()
    try: r=await co; print(f"DRV {n}: OK {r if r is not None else ''} [{time.time()-t:.2f}s]",flush=True); return r
    except BaseException as e: print(f"DRV {n}: {type(e).__name__}: {str(e)[:170]} [{time.time()-t:.2f}s]",flush=True)
async def main():
    print("pylabrobot",pylabrobot.__file__)
    d=PreciseFlexDriver(host="127.0.0.1",port=PORT,gripper_length=162,gripper_z_offset=-51.25,closed_gripper_position=70)
    pf=PreciseFlex400(driver=d); c=d.send_command
    await show("setup",pf.setup(with_light_greeting=False)); print("DRV has_rail",d.rail is not None, d.rail and d.rail.configuration)
    arm=d.arm
    if not RAIL:
        P=Coordinate(500,0,150)
        await show("move_to_location",arm.move_to_location(Coordinate(500,0,250),0,orientation="right"))
        await show("pick, no plate",arm.pick_up_at_location(P,0,85.5))
        z=150+46.0; await c(f"!plate=(500.0,0.0,{z})")
        await show("pick, plate there",arm.pick_up_at_location(P,0,85.5))
        await show("place",arm.drop_at_location(Coordinate(480,60,150),0,85.5))
        await show("jaws on nothing",d.gripper.close()) if False else None
        await c('!err=(-3100,"Hard envelope error. Robot 1: 2")'); await c("!power=False") if False else None
        await show("move after a crash",arm.move_to_location(Coordinate(500,0,250),0))
        await c("!held=True"); await show("recover_from_fault while holding",d.recover_from_fault())
        await c("!drop=True"); await show("move, cable pulled",arm.move_to_location(Coordinate(520,0,250),0))
        await show("next command",d.request_system_state())
    else:
        await show("rail.move_rail(200)",d.rail.move_rail(200))
        await show("move_to_location, rail 100",arm.move_to_location(Coordinate(600,0,250),0,orientation="right",rail_position=100))
        await show("pose",arm.request_gripper_pose())
        j=await arm.request_joint_state(); j[A.RAIL]=-300; await show("move_to_joint_state rail -300",arm.move_to_joint_state(j))
        await show("pick_up_at_location, rail 250",arm.pick_up_at_location(Coordinate(750,0,150),0,85.5,rail_position=250))
        print("DRV rail now",(await arm.request_joint_state())[A.RAIL])
        await c("!obstacle=0"); await show("move_rail(-400) with an obstacle at 0",d.rail.move_rail(-400)); await show("next move",arm.move_to_location(Coordinate(-100,300,250),90,rail_position=-400))
        await show("own pick on rail",own_pick(d,arm,c))
    await show("stop",pf.stop())
async def own_pick(d,arm,c):
    await c("!obstacle=None"); await d.recover_from_fault(); g=d.gripper
    if hasattr(g,"open"): await g.open()
    R=-200; x,y,z,yaw=R+500,0,150,0
    await arm.move_to_location(Coordinate(x,y,z+100),yaw,orientation="right",rail_position=R)
    await arm._wait_for_eom()
    await arm.move_to_location(Coordinate(x,y,z),yaw,orientation="right",rail_position=R)
    await c("!plate=(1,1,1)"); await g.move_to_jaw_position(85.5)
    w=await arm.request_joint_state(); closed=await g.sense_fully_closed()
    await arm.move_to_location(Coordinate(x,y,z+100),yaw,orientation="right",rail_position=R)
    return f"jaw units {w[A.GRIPPER]}, fully closed={closed}, rail {w[A.RAIL]}"
asyncio.run(main())
