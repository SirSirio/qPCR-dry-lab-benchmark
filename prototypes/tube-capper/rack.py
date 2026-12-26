"""LVL LX1000 / MX500 rack as a PyLabRobot TubeRack, on a STARlet deck. Numbers from the maker's drawings."""
import sys,asyncio
from pylabrobot.resources import TubeRack,Tube,ResourceHolder,Coordinate
def safe_rack(name,kind,capped=False):
    H=dict(LX1000=(41.65,46.8,48.9,1000),MX500=(26.1,26.5,28.6,500))[kind]; body,tube_h,capped_h,vol=H
    d=6.55; items={}
    for c in range(12):
        for r in range(8):
            x=127.76/2+(-49.5+9*c); y=85.48/2+(31.5-9*r)
            h=ResourceHolder(name=f"{name}_{'ABCDEFGH'[r]}{c+1}",size_x=d,size_y=d,size_z=tube_h); h.location=Coordinate(x-d/2,y-d/2,0.3); items[f"{'ABCDEFGH'[r]}{c+1}"]=h
    k=TubeRack(name=name,size_x=127.76,size_y=85.48,size_z=body,ordered_items=items,model=f"LVL_SAFE_{kind}_rack")
    for key,h in items.items(): h.assign_child_resource(Tube(name=f"{name}_tube_{key}",size_x=d,size_y=d,size_z=tube_h,max_volume=vol,material_z_thickness=1.2,bottom_type="U"),location=Coordinate.zero())
    return k
if __name__=="__main__":
    from pylabrobot.resources.hamilton import STARLetDeck
    import pylabrobot.resources as R
    from pylabrobot.resources.hamilton import plate_carriers as pc
    names=[n for n in dir(pc) if "AC" in n or "00" in n]; print(names[:14])
    deck=STARLetDeck()
    car=pc.PLT_CAR_L5AC_A00("plates"); deck.assign_child_resource(car,rails=1)
    for k in("LX1000","MX500"):
        rk=safe_rack("rack_"+k,k)
        car[0 if k=="LX1000" else 1]=rk
        for w in("A1","H12"):
            t=rk.get_tube(w); p=t.get_absolute_location("c","c","b"); print(k,w,"centre",(round(p.x,2),round(p.y,2)),"cavity bottom z",round(p.z+1.2,2),"rim z",round(p.z+t.get_size_z(),2))
