"""What stands on the deck of the OT-2 in the gel project: the owner's printed parts, strips, tubes, gels and tips. Start with `build_deck`."""

from .contents import CLEAR, Contents
from .resource import (LADDER, LOADING_BUFFER, PROTOCOL_POINTS, SAMPLE_WITH_BUFFER, FilterTip20, GelLane, GelWell, MicroTube, PcrStrip, PcrTube,
                       Printed, Thing, TipRack20, buffer_rack, build_deck, compare_with_protocol, dress_trash, fill, gel, put_rack, rack_holder,
                       strip_rack)
