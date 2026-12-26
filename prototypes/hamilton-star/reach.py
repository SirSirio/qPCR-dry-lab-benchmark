import asyncio, math
from pylabrobot.hamilton.star.device import STAR, STARlet, STARPlus
async def main():
  for f, w in ((STARlet,1130.0),(STAR,1667.0),(STARPlus,2163.5)):
    s = f(simulation=True, extension_housing=False); await s.setup()
    c = s.iswap.configuration; a = s.x_arm.configuration
    ex = [round(x + c.elbow_x_offset,1) for x in a.x_range]; exm=[round(x - c.elbow_x_offset,1) for x in a.x_range]
    L = c.link_1_length + c.tool_length
    dx = s.deck.location.x
    print(f.__name__, "arm x", a.x_range, "offset", c.elbow_x_offset, "L", L, "deck at", s.deck.location, "sum", ex, "diff", exm, "elbow y", c.elbow_y_min, c.elbow_y_max, "z", [round(c.z_increments_to_mm(i),1) for i in c.z_range_increments])
    for nm,e in (("+",ex),("-",exm)): print("   offset",nm,"grip centre x", round(e[0]-L,1), round(e[1]+L,1), "=> beyond housing left", round(-(e[0]-L)-dx,1), "right", round(e[1]+L-(w-dx),1))
asyncio.run(main())
