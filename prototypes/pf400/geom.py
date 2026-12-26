import asyncio,json,math
from pylabrobot.brooks.precise_flex import PreciseFlex400
from pylabrobot.brooks.precise_flex.kinematics import PreciseFlexAxis as A
async def main():
    d=PreciseFlex400(simulation=True); await d.setup(with_light_greeting=False)
    a=d.arm; 
    import inspect
    o={}
    for w in (69,85.5,127.8,134): o[w]=a._get_gripper_outlines(w)
    r={"col":a._get_column_outline(),"base":a._get_base_plate_outline(),"link2":a._get_link_2_outline(),"grip":{str(k):v for k,v in o.items()},"below":a._get_gripper_below_flange_plane()}
    json.dump(r,open("run/geom.json","w"),indent=0)
    for k,v in r.items(): print(k,json.dumps(v,default=str)[:900])
    for n in ("link_1","link_2"):
        l=getattr(a,n,None); print(n,l and (l.get_size_x(),l.get_size_y(),l.get_size_z(),l.proximal_joint,l.distal_joint,l.location))
    print(d.driver.arm.configuration)
asyncio.run(main())
