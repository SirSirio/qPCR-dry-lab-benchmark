"""Room in the browser; does what is written in cmd.txt, line by line."""
import asyncio, logging
from room import *
async def main():
    logging.disable(logging.INFO)
    with quiet(): w=await build(plates=26,tips=5)
    room,body,spin,inc,plate,star,cyt=(w[k] for k in "room body spin inc plate star cyt".split())
    for i,r in enumerate(w["racks"]): r.location=Coordinate(60+i*230,60,30)
    tray=part("tray",(140,100,8),[.9,.5,.1,1]); body.assign_child_resource(tray,location=Coordinate(138,25,110))
    rotor=part("rotor",(260,60,10),[.9,.5,.1,1]); spin.assign_child_resource(rotor,location=Coordinate(60,125,255))
    red=part("lamp_red",(30,30,30),[1,0,0,1]); body.assign_child_resource(red,location=Coordinate(10,10,300))
    # a standing resource with a declared joint: does it move?
    j=Part(name="jointed",size_x=140,size_y=100,size_z=8,category="machine_part",model="jointed")
    j.mesh={"path":str(MODELS/"part_tray.glb"),"units":"m","up":"Z","joints":{"drawer":{"node":"part","axis":"y","type":"prismatic"}}}
    j.live={"joints":{"drawer":0}}; room.assign_child_resource(j,location=Coordinate(4400,300,900))
    v=Viewer3D(room,open_browser=False,models_root=str(MODELS),name="scratch",fs_port=int(sys.argv[1]),ws_port=int(sys.argv[1])+500)
    with quiet(): await v.start()
    here=Path(__file__).parent; (here/"url.txt").write_text(v.url); cmd=here/"cmd.txt"; cmd.write_text("")
    g=dict(globals()); g.update(locals()); done=0; t0=time.time()
    while time.time()-t0<900:
        lines=cmd.read_text().splitlines()
        for l in lines[done:]:
            if l=="quit": await v.stop(); print("stopped"); return
            try: exec(l,g); print("did",l,flush=True)
            except Exception as e: print("ERR",l,repr(e),flush=True)
        done=max(done,len(lines)); await asyncio.sleep(.05)
    await v.stop()
asyncio.run(main())
