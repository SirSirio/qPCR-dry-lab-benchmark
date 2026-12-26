"""Scratch: four machines in one container-sized room, own GLB files, no edit of the package."""
import fake_ftdi
import asyncio, contextlib, io, json, logging, os, struct, sys, time, urllib.request
from pathlib import Path
from pylabrobot.hamilton.star.device import STARlet
from pylabrobot.legacy.liquid_handling import LiquidHandler
from pylabrobot.legacy.liquid_handling.backends.chatterbox import LiquidHandlerChatterboxBackend
from pylabrobot.legacy.storage.incubator import Incubator
from pylabrobot.legacy.storage.chatterbox import IncubatorChatterboxBackend
from pylabrobot.legacy.storage.cytomat.racks import cytomat_rack_38mm_13
from pylabrobot.legacy.centrifuge.highres.microspin import MicroSpin
from pylabrobot.agilent.biotek.cytation import Cytation5
from pylabrobot.resources import Coordinate, Resource, ResourceHolder, Rotation, set_volume_tracking
from pylabrobot.resources.hamilton import STARLetDeck, hamilton_plate_carrier_L5_ac, hamilton_tip_carrier_L5, hamilton_96_tiprack_300uL_filter
from pylabrobot.resources.corning import cor_96_wellplate_360uL_Fb
from pylabrobot.visualizer3D.facility import Facility
from pylabrobot.visualizer3D.server import Viewer3D

MODELS = Path(__file__).resolve().parents[1] / "models"

def box_glb(sx, sy, sz, rgba):
    """One box as a GLB: metres, Z up, corner at the origin."""
    c=[(x*sx/1000,y*sy/1000,z*sz/1000) for x in (0,1) for y in (0,1) for z in (0,1)]
    faces=[((0,1,3,2),(-1,0,0)),((4,6,7,5),(1,0,0)),((0,4,5,1),(0,-1,0)),((2,3,7,6),(0,1,0)),((0,2,6,4),(0,0,-1)),((1,5,7,3),(0,0,1))]
    pos=[];nor=[];idx=[]
    for f,n in faces:
        b=len(pos); pos+=[c[i] for i in f]; nor+=[n]*4; idx+=[b,b+1,b+2,b,b+2,b+3]
    P=b"".join(struct.pack("<3f",*p) for p in pos);N=b"".join(struct.pack("<3f",*p) for p in nor);I=b"".join(struct.pack("<I",i) for i in idx)
    B=P+N+I
    doc={"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"mesh":0,"name":"part"}],
     "meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]}],
     "materials":[{"doubleSided":True,"pbrMetallicRoughness":{"baseColorFactor":rgba,"metallicFactor":0.1,"roughnessFactor":0.6}}],
     "buffers":[{"byteLength":len(B)}],
     "bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":len(P)},{"buffer":0,"byteOffset":len(P),"byteLength":len(N)},{"buffer":0,"byteOffset":len(P)+len(N),"byteLength":len(I)}],
     "accessors":[{"bufferView":0,"componentType":5126,"count":len(pos),"type":"VEC3","min":[0,0,0],"max":[sx/1000,sy/1000,sz/1000]},
                  {"bufferView":1,"componentType":5126,"count":len(nor),"type":"VEC3"},{"bufferView":2,"componentType":5125,"count":len(idx),"type":"SCALAR"}]}
    t=json.dumps(doc).encode(); t+=b" "*(-len(t)%4)
    return struct.pack("<4sII",b"glTF",2,28+len(t)+len(B))+struct.pack("<II",len(t),0x4E4F534A)+t+struct.pack("<II",len(B),0x4E4942)+B

class Part(Resource):
    """A moving part of a machine that also publishes whatever live state we give it."""
    def __init__(self, *a, **k):
        super().__init__(*a, **k); self.live = {}
    def serialize_state(self):
        return {**super().serialize_state(), **self.live}
    def publish(self, **live):
        self.live.update(live); self._state_updated()

def part(name, size, rgba, category="machine_part"):
    MODELS.mkdir(exist_ok=True); f=f"part_{name}.glb"; (MODELS/f).write_bytes(box_glb(*size, rgba))
    p=Part(name=name,size_x=size[0],size_y=size[1],size_z=size[2],category=category,model=f"part_{name}")
    p.reference_glb=f
    return p

async def build(plates=0, tips=0):
    set_volume_tracking(True)
    room=Facility(name="room",size_x=5870,size_y=2350,size_z=2390)
    deck=STARLetDeck(name="deck")
    lh=LiquidHandler(backend=LiquidHandlerChatterboxBackend(num_channels=8),deck=deck)
    star=STARlet(simulation=True,deck=deck,extension_housing=False)
    pc=hamilton_plate_carrier_L5_ac(name="plate_carrier"); deck.assign_child_resource(pc,track=13)
    plate=cor_96_wellplate_360uL_Fb(name="plate_1"); pc[2]=plate
    tc=hamilton_tip_carrier_L5(name="tip_carrier"); deck.assign_child_resource(tc,track=20)
    for i in range(tips): tc[i]=hamilton_96_tiprack_300uL_filter(name=f"tips_{i}")
    room.assign_child_resource(star,location=Coordinate(1500,300,900))
    racks=[cytomat_rack_38mm_13(name=f"rack_{i}") for i in range(2)]
    inc=Incubator(backend=IncubatorChatterboxBackend(),name="cytomat",size_x=572,size_y=687,size_z=905,racks=racks,
                  loading_tray_location=Coordinate(283.6,573.3,654),model="Thermo Cytomat 2 LiN")
    inc.reference_glb="thermo_cytomat.glb"
    room.assign_child_resource(inc,location=Coordinate(100,300,900))
    import inspect; cyt=Cytation5(name="cytation",use_cam=False,**({"port":"COM99"} if "port" in inspect.signature(Cytation5).parameters else {}))
    body=Resource(name="cytation",size_x=416,size_y=514.5,size_z=445,category="device",model="biotek_cytation_5")
    body.reference_glb="biotek_cytation_5.glb"
    body.assign_child_resource(cyt.plate_holder,location=Coordinate(144.1,30,125))
    room.assign_child_resource(body,location=Coordinate(3000,300,900))
    spin=MicroSpin(name="microspin",host="127.0.0.1")
    spin.reference_glb="microspin.glb"
    room.assign_child_resource(spin,location=Coordinate(3700,300,900))
    for i in range(plates):
        s=list(racks[i//13].sites.values())[i%13]; s.assign_child_resource(cor_96_wellplate_360uL_Fb(name=f"stored_{i}"))
    await star.setup(); await lh.setup()
    return dict(room=room,star=star,lh=lh,deck=deck,pc=pc,plate=plate,inc=inc,racks=racks,cyt=cyt,body=body,spin=spin)

@contextlib.contextmanager
def quiet():
    with contextlib.redirect_stdout(io.StringIO()): yield
