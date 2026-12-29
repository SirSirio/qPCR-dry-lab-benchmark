"""Plates and tips as they really are: the inside of the wells, the level that follows from the volume, and where a tip can stand. See NOTES.md."""

from .dress import dress
from .page import well_liquid
from .plates import inside_of, solid_of
from .shapes import Inside
from .tips import Stand, Tip, can_stand, lowest, tip_shape

__all__ = ["Inside", "Stand", "Tip", "can_stand", "dress", "inside_of", "lowest", "solid_of", "tip_shape", "well_liquid"]
