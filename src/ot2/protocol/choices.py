"""What the operator chooses before a run: the run parameters of the original protocol, with the same names, defaults and limits."""

from dataclasses import dataclass, field, fields

LB_EXTRA_VOLUME = 0.01      # µL, a trace more loading buffer in the tip than it gives (fixed in the original)
AIR_GAP_GEL = 1.0           # µL of air above the liquid, in all tips that load a sample into the gel
TIP_HOLDS = 20.0            # µL, liquid and air together
STRIPS_ON_DECK = 12         # the original knows the places of 12 strips, although it lets one choose up to 18
STRIPS_ON_GEL_1 = 6


def choice(default, says, lowest=None, highest=None):
    return field(default=default, metadata={"says": says, "lowest": lowest, "highest": highest})


@dataclass(frozen=True)
class Choices:
    num_PCR_strips: int = choice(6, "How many strips the robot should process (6 strips = 1 gel)", 1, 18)
    Loading_Buffer: bool = choice(True, "Mix the samples with loading buffer first?")
    sample_volume: float = choice(5.0, "Volume taken from each tube of a strip, in µL", 1.0, 20.0)

    use_ladder_1: bool = choice(True, "Load DNA Ladder 1 from its Eppendorf tube?")
    ladder_1_left: bool = choice(True, "Ladder 1 in the left lane of gel 1?")
    ladder_1_right: bool = choice(True, "Ladder 1 in the right lane of gel 1?")
    use_ladder_2: bool = choice(False, "Load DNA Ladder 2 from its Eppendorf tube?")
    ladder_2_left: bool = choice(False, "Ladder 2 in the left lane of gel 1?")
    ladder_2_right: bool = choice(False, "Ladder 2 in the right lane of gel 1?")

    ladder_1_left_gel2: bool = choice(True, "Ladder 1 in the left lane of gel 2?")
    ladder_1_right_gel2: bool = choice(True, "Ladder 1 in the right lane of gel 2?")
    ladder_2_left_gel2: bool = choice(False, "Ladder 2 in the left lane of gel 2?")
    ladder_2_right_gel2: bool = choice(False, "Ladder 2 in the right lane of gel 2?")

    single_lane_column: int = choice(12, "Column of the tip rack in slot 11 from which single tips are taken", 1, 12)
    single_lane_remaining_tips: int = choice(8, "How many tips are left in that column", 0, 8)

    def __post_init__(self):
        """The Opentrons app refuses a value outside the limits, so we do, too."""
        for one in fields(self):
            value, lowest, highest = getattr(self, one.name), one.metadata["lowest"], one.metadata["highest"]
            right_kind = type(value) is one.type or (one.type is float and type(value) is int)
            if not right_kind:
                raise TypeError(f"{one.name} must be {one.type.__name__}, not {value!r}")
            if lowest is not None and not lowest <= value <= highest:
                raise ValueError(f"{one.name} must be from {lowest} to {highest}, not {value}")

    # ---- what follows from the choices

    @property
    def lb_volume(self) -> float:
        """µL of loading buffer for one sample: it is 6 times concentrated, so 1 part buffer to 5 parts sample."""
        return self.sample_volume / 5.0

    @property
    def lb_total_per_well(self) -> float:
        """µL that each well of the loading buffer strip needs for all samples, and 2 µL more."""
        return (self.lb_volume + LB_EXTRA_VOLUME) * self.num_PCR_strips + 2.0

    @property
    def ladders(self) -> list[tuple[int, int, str]]:
        """(ladder, gel, side) in the order of loading."""
        found = []
        for gel, tail in ((1, ""), (2, "_gel2")):
            for side in ("left", "right"):
                for ladder in (1, 2):
                    if getattr(self, f"use_ladder_{ladder}") and getattr(self, f"ladder_{ladder}_{side}{tail}"):
                        found.append((ladder, gel, side))
                        break
        return found

    def warnings(self) -> list[str]:
        """What will go wrong or surprise with these choices. The original says nothing of it beforehand, and ours changes nothing: it only tells."""
        found = []
        strips = min(self.num_PCR_strips, STRIPS_ON_DECK)
        if self.num_PCR_strips > STRIPS_ON_DECK:
            found.append(f"{self.num_PCR_strips} strips are chosen, but only {STRIPS_ON_DECK} have a place on the deck: the others are not loaded.")
        singles = len(self.ladders) + self.Loading_Buffer
        if singles > self.single_lane_remaining_tips:
            found.append(f"The run needs {singles} single tips and only {self.single_lane_remaining_tips} are left: it will stop half way.")
        if strips <= STRIPS_ON_GEL_1 and any(gel == 2 for _, gel, _ in self.ladders):
            found.append("No sample goes to gel 2, but the ladders for gel 2 are switched on: they are loaded there, also if no gel stands there.")
        if self.Loading_Buffer and self.lb_total_per_well > TIP_HOLDS - LB_EXTRA_VOLUME:
            found.append(f"{self.lb_total_per_well:.2f} µL of loading buffer per well need more than one filling of the tip: the run will stop "
                         "at the second well, because a little stays in the tip each time.")
        in_the_tip = self.sample_volume + AIR_GAP_GEL + (LB_EXTRA_VOLUME if self.Loading_Buffer else 0)
        if in_the_tip > TIP_HOLDS:
            found.append(f"Air gap and sample are {in_the_tip:g} µL and a tip holds {TIP_HOLDS:g}: the run will stop at the first strip.")
        if self.Loading_Buffer and self.lb_volume < 1:
            found.append(f"{self.lb_volume:g} µL of loading buffer per sample is less than the 1 µL for which the pipette is made: it will not be exact.")
        return found
