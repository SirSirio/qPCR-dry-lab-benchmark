"""Hamilton's carriers and troughs as they really look, and what is inside a trough. What is measured and what is a guess: NOTES.md."""

from .dress import dress
from .inside import Inside, add_shape, inside_of, round_inside
from .page import vessel_liquid

__all__ = ["Inside", "add_shape", "dress", "inside_of", "round_inside", "vessel_liquid"]
