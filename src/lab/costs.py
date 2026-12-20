"""What the simulated lab charges: time and money per plate and per sequencing batch.

Public: the agent may know its prices. Pipetting time scales with the wells used; sealing and the
qPCR run take the same time however full the plate is. Sequencing takes one batch's time however
many wells go in it, and costs per well.
"""

from __future__ import annotations

from dataclasses import dataclass, fields


@dataclass(frozen=True)
class CostTable:
    PIPETTE_FULL_PLATE_MIN = 15.0
    SEAL_MIN = 2.0
    QPCR_MIN = 90.0                 # including the melt curve
    SEQUENCING_BATCH_MIN = 240.0
    EUR_PER_WELL = 0.40             # reagents
    EUR_PER_WELL_SEQUENCED = 15.00
    PLATES_PER_STRATEGY = 3         # level 1, and the most before the condition is locked
    MEASURE_PLATES = 2              # levels 2-3: after the lock, plus any development plate not used
    WELLS_PER_PLATE = 96


@dataclass(frozen=True)
class Spend:
    plates: int = 0
    wells: int = 0
    wells_sequenced: int = 0
    eur: float = 0.0
    minutes: float = 0.0
    tool_calls: int = 0

    def __add__(self, other: "Spend") -> "Spend":
        return Spend(**{f.name: getattr(self, f.name) + getattr(other, f.name)
                        for f in fields(self)})

    def to_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)}

    @classmethod
    def from_dict(cls, d: dict) -> "Spend":
        return cls(**d)


def plate_spend(wells_used: int) -> Spend:
    """One plate: pipetting pro rata by wells, then a full seal and a full qPCR run."""
    t = CostTable
    minutes = t.PIPETTE_FULL_PLATE_MIN * wells_used / t.WELLS_PER_PLATE + t.SEAL_MIN + t.QPCR_MIN
    return Spend(plates=1, wells=wells_used, eur=wells_used * t.EUR_PER_WELL, minutes=minutes)


def sequencing_spend(n_wells: int) -> Spend:
    """One sequencing batch: its time once, its price per well."""
    t = CostTable
    return Spend(wells_sequenced=n_wells, eur=n_wells * t.EUR_PER_WELL_SEQUENCED,
                 minutes=t.SEQUENCING_BATCH_MIN)
