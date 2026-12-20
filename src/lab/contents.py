"""What is really in one well. PUBLIC; must never import src.lab.truth.

Rows and plates belong to the layout, not to one well's contents.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class WellContents:
    annealing_temp_c: float
    mg_mM: float
    primer_pair: str      # a key of src.lab.primers.PRIMER_PAIRS
    primer_nM: float      # each primer
    template_copies: float
    cycles: int
    inhibitor: float = 0.0   # PCR inhibitor in the well, relative: 1.0 halves the enzyme's activity
