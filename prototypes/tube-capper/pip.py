import asyncio
from rack import safe_rack
from pylabrobot.legacy.liquid_handling import LiquidHandler
from pylabrobot.legacy.liquid_handling.backends import LiquidHandlerChatterboxBackend
from pylabrobot.resources.hamilton import STARLetDeck,TIP_CAR_480_A00,hamilton_96_tiprack_300uL_filter
from pylabrobot.resources.hamilton.plate_carriers import PLT_CAR_L5AC_A00
async def main():
    deck=STARLetDeck(); lh=LiquidHandler(backend=LiquidHandlerChatterboxBackend(),deck=deck); await lh.setup()
    tc=TIP_CAR_480_A00("tc"); tc[0]=tr=hamilton_96_tiprack_300uL_filter("tips"); deck.assign_child_resource(tc,rails=1)
    pc=PLT_CAR_L5AC_A00("pc"); pc[0]=r=safe_rack("samples","MX500"); deck.assign_child_resource(pc,rails=8)
    tubes=[r.get_tube(f"{x}1") for x in "ABCDEFGH"]
    for t in tubes: t.tracker.set_volume(400)
    await lh.pick_up_tips(tr["A1:H1"]); await lh.aspirate(tubes,vols=[200]*8); print("left in A1:",tubes[0].tracker.get_used_volume())
asyncio.run(main())
