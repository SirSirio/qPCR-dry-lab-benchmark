"""What the operator chooses before a run: the run parameters of the original protocol, with the same names, defaults and limits."""

from dataclasses import dataclass, field, fields

LB_EXTRA_VOLUME = 0.01      # µL, a trace more loading buffer in the tip than it gives (fixed in the original)
AIR_GAP_GEL = 1.0           # µL of air above the liquid, in all tips that load a sample into the gel
TIP_HOLDS = 20.0            # µL, liquid and air together
ROUNDING = 1e-9             # µL, what a computer loses when it adds 0.1 and 0.2
STRIPS_ON_DECK = 12         # the original knows the places of 12 strips, although it lets one choose up to 18
STRIPS_ON_GEL_1 = 6
SIDES = ("left", "right")
SINGLE_TIP_ROWS = "HGFEDCBA"    # single tips are taken from the front to the back: so the nozzles without a tip never stand over a tip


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
    def mix_volume(self) -> float:
        """µL that go up and down to mix a sample with loading buffer."""
        return self.sample_volume * 0.6

    @property
    def single_tips_needed(self) -> int:
        """One for the loading buffer and one for each ladder lane."""
        return self.Loading_Buffer + len(self.ladders(1)) + len(self.ladders(2))

    @property
    def strips(self) -> range:
        """The numbers of the strips that are really loaded."""
        return range(1, min(self.num_PCR_strips, STRIPS_ON_DECK) + 1)

    @property
    def lb_total_per_well(self) -> float:
        """µL that each well of the loading buffer strip needs for all samples, and 2 µL more."""
        return (self.lb_volume + LB_EXTRA_VOLUME) * self.num_PCR_strips + 2.0

    def lb_transfers(self) -> list[tuple[int, float]]:
        """How the loading buffer strip is filled: (well, µL), one after the other with the same tip. What does not fit into the tip goes in parts."""
        most_at_once, transfers = TIP_HOLDS - LB_EXTRA_VOLUME, []
        for well in range(8):
            remaining = self.lb_total_per_well
            while remaining > 0:
                volume = min(remaining, most_at_once)
                transfers.append((well, volume))
                remaining -= volume
        return transfers

    def lb_stops_at(self) -> int | None:
        """The well (1 to 8) at which the tip is too full. A trace stays in it after each transfer, and the traces add up."""
        in_the_tip = 0.0
        for well, volume in self.lb_transfers():
            in_the_tip += LB_EXTRA_VOLUME
            if in_the_tip + volume > TIP_HOLDS + ROUNDING:
                return well + 1
        return None

    def wants_ladder(self, ladder: int, gel: int, side: str) -> bool:
        """The switch of one lane, for example `ladder_1_left`, or `ladder_1_left_gel2`."""
        return getattr(self, f"ladder_{ladder}_{side}" + ("_gel2" if gel == 2 else ""))

    def both_ladders(self, gel: int) -> list[str]:
        """The sides of a gel for which both ladders are chosen. As in the original this counts also if one of the two is not used at all."""
        return [side for side in SIDES if self.wants_ladder(1, gel, side) and self.wants_ladder(2, gel, side)]

    def ladders(self, gel: int) -> list[tuple[int, str]]:
        """(ladder, side) for one gel, in the order of loading."""
        used = [ladder for ladder, use in ((1, self.use_ladder_1), (2, self.use_ladder_2)) if use]
        return [(ladder, side) for side in SIDES for ladder in used if self.wants_ladder(ladder, gel, side)]

    def warnings(self) -> list[str]:
        """What will go wrong or surprise with these choices. The original says nothing of it beforehand, and ours changes nothing: it only tells."""
        found = []
        for gel in (1, 2):
            for side in self.both_ladders(gel):
                found.append(f"Both ladders are chosen for the {side} lane of gel {gel}: the run will stop when it comes to the ladders.")
        if self.single_tips_needed > self.single_lane_remaining_tips:
            found.append(f"The run needs {self.single_tips_needed} single tips and only {self.single_lane_remaining_tips} are left: "
                         "the run will stop when the next one is needed.")
        if self.Loading_Buffer and (well := self.lb_stops_at()):
            found.append(f"Each well of the loading buffer strip needs {self.lb_total_per_well:.2f} µL. A little stays in the tip each time, so at well "
                         f"{well} of 8 the next filling does not fit into the tip: the run will stop there.")
        in_the_tip = self.sample_volume + AIR_GAP_GEL + (LB_EXTRA_VOLUME if self.Loading_Buffer else 0)
        if in_the_tip > TIP_HOLDS + ROUNDING:
            found.append(f"Air gap and sample are {in_the_tip:g} µL and a tip holds {TIP_HOLDS:g}: the run will stop at the first strip.")
        if self.num_PCR_strips > STRIPS_ON_DECK:
            found.append(f"{self.num_PCR_strips} strips are chosen, but only {STRIPS_ON_DECK} have a place on the deck: the others are not loaded.")
        if self.num_PCR_strips <= STRIPS_ON_GEL_1 and self.ladders(2):
            found.append("No sample goes to gel 2, but ladders for gel 2 are switched on: they are loaded there, also if no gel stands there.")
        if self.Loading_Buffer and self.lb_volume < 1:
            found.append(f"{self.lb_volume:g} µL of loading buffer per sample is less than the 1 µL for which the pipette is made"
                         + (f", and so is the mixing with {self.mix_volume:g} µL" if self.mix_volume < 1 else "") + ": it will not be exact.")
        return found
