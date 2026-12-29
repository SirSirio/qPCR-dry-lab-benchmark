"""What a run will do, worked out before anything moves: which sample goes where, how much of what, which tips, in which steps.

    plan = make_plan(Choices(strips=6, in_tube=10, to_load=6), tips)
    plan.ready              # False if something must be changed first; plan.messages says what
    plan.to_json()          # the same for the page

Pure arithmetic: no robot and no page in here. load.py does what the plan says, step by step.

The order in the gel is the order of the numbers on the racks. A rack holds two strips: the odd numbers in the left one, the even numbers in the right
one, number 1 at the front. A gel has two lines of 24 wells: line 1 takes the samples 1 to 24, line 2 takes 25 to 48. Gel 2 goes on with 49 to 96.

    strip  1: 1 3 5 ... 15       strip  2: 2 4 6 ... 16         both whole into line 1, one between the other
    strip  3: 17 19 ... 31       strip  4: 18 20 ... 32         front halves (17 to 24) into line 1, back halves (25 to 32) into line 2
    strip  5: 33 35 ... 47       strip  6: 34 36 ... 48         both whole into line 2

A ladder at the right end of a line has a well of its own. At the left end it takes the first well, and the sample of that well (1, 25, 49, 73) is left
out: its tube in the strip stays empty. The robot cannot bring that ladder straight from its big tube into the gel: only the 4th to the 8th nozzle reach the
first well, and with a single tip on one of those the others would hit the tip rack behind the big tubes. So a single tip puts the ladder into
the empty tube, and from there it goes into the gel together with the other samples of the strip. That it gets no buffer, those are mixed before, with
7 tips (or 3, for the half strip), and loaded with fresh ones.
"""

import math
from dataclasses import dataclass, field, replace

from .tips import SINGLE_TIPS, STRIP_TIPS, NextTips, NoTips, Tips

FEWEST_STRIPS, MOST_STRIPS = 2, 12
STRIPS_ON_A_GEL = 6
WELLS_IN_A_LINE = 24
LINES = [(1, 1), (1, 2), (2, 1), (2, 2)]        # (gel, line)
LADDERS = ("none", "ladder_1", "ladder_2")
LADDER_NAMES = {"ladder_1": "ladder 1", "ladder_2": "ladder 2"}

# ---- volumes, all in µL
AIR = 1.0                       # above the liquid in each tip that loads a gel. It stays in the tip
TIP_HOLDS = 20.0
MOST_TO_LOAD = TIP_HOLDS - AIR
LEAST = 1.0                     # less than this the pipette is not made for
WELL_HOLDS = 11.0               # a well of the gel, by the maker's page of the comb
LADDER_WELL_HOLDS = 6.0         # the well for the ladder is narrower, measured in a photo of the comb
BUFFER_PORTION = 18.0           # the most at once from the buffer tube: so there is room for the trace that stays in the tip
SPARE_IN_BUFFER_STRIP = 2.0     # in each tube of the buffer strip, more than the samples need
SPARE_FOR_A_STRIP = 0.25        # or so much for each strip, if that is more: a tip that dips in takes a little away on its outside
TUBE_HOLDS = 200.0              # a tube of a strip
BUFFER_TUBE_HOLDS = 1400.0
MIX_SHARE, MOST_TO_MIX = 0.6, 18.0      # so much of the mixture goes up and down
WELL_MIXED_UP_TO = 30.0         # in a tube, without the buffer. Above it one stroke moves less than half of the mixture
AIR_INTO_THE_GEL = 0.0          # after the sample. The original gives 1.0, all the air: for a try, if a drop stays in the tips
LEFT_IN_BUFFER_TUBE = 200.0     # below the place where the tip draws: it stays high in that tube, see table.py
LEFT_IN_LADDER_TUBE = 30.0
LEFT_OF_START_LADDER = 2.0      # in the tube of the strip from which a ladder goes into the first well
MIX_CYCLES = 5

# ---- times, in seconds. The plunger's speeds are the real ones; the ways between were measured in the 3D lab, which moves as fast as a real OT-2
FLOW, INTO_THE_GEL = 7.6, 1.0           # µL/s, and so slowly into the gel, or the sample would swirl out of its well
HOMING, TAKE_AND_THROW, ONE_TRANSFER = 10.6, 9.9, 3.4       # the ways for one tip, and for one portion of buffer
LADDER_WAYS, SAMPLE_WAYS, BUFFER_WAYS = 15.3, 16.4, 2.1     # the last one: the ways that mixing with buffer adds
MIX_WAYS = 12.6                                             # only mixing, and then the tips away


@dataclass(frozen=True)
class Choices:
    strips: int = 6
    in_tube: float = 10.0                       # µL in each tube when the person puts the strips on the deck
    to_load: float = 6.0                        # µL into each well of the gel, sample and buffer together
    buffer: str = "mix"                         # "mix": the robot adds loading buffer. "in_samples": it is in the tubes already
    ladders: dict[str, str] = field(default_factory=lambda: {f"{gel}-{line}": "ladder_1" for gel, line in LINES})    # "gel-line" -> which

    ladders_start: dict[str, str] = field(default_factory=lambda: {f"{gel}-{line}": "none" for gel, line in LINES})  # in the first well of the line

    def ladder(self, gel: int, line: int) -> str:
        """At the right end, in the narrow well."""
        return self.ladders.get(f"{gel}-{line}", "none")

    def start_ladder(self, gel: int, line: int) -> str:
        """At the left end, in the first well instead of its sample. "none" if no strip stands there."""
        return self.ladders_start.get(f"{gel}-{line}", "none") if number_of(gel, line, 1) in self.places_with_strips else "none"

    @property
    def places_with_strips(self) -> set[int]:
        return {sample for strip in range(1, self.strips + 1) for sample in samples_of(strip)}

    @property
    def empty_tubes(self) -> dict[int, str]:
        """Number of a sample that is left out -> the ladder that takes its place."""
        return {number_of(gel, line, 1): ladder for gel, line in LINES if (ladder := self.start_ladder(gel, line)) != "none"}


@dataclass(frozen=True)
class Message:
    level: str                                  # "stop": the run does not begin. "warning": it does
    field: str                                  # the choice that it is about, or "tips"
    text: str
    slot: int | None = None                     # of the rack, if it is about tips


@dataclass(frozen=True)
class Step:
    n: int
    kind: str                                   # buffer, ladder, mix, strip, half
    text: str
    tips: list[str]                             # names of the spots, from the back to the front
    slot: int                                   # of the tip rack
    strip: int | None = None
    half: str | None = None                     # front, back
    gel: int | None = None
    line: int | None = None
    wells: list[int] = field(default_factory=list)      # numbers in the line, from the back to the front, one for each tip
    ladder: str | None = None
    at: str | None = None                       # of a ladder: "end", into its own well; "start", into the empty tube of the strip
    mixed_before: bool = False                  # with buffer, in a step of its own, because a ladder came into the strip after it
    seconds: float = 0.0


@dataclass(frozen=True)
class Plan:
    choices: Choices
    steps: list[Step]
    messages: list[Message]
    tips_gone: dict[int, list[str]]             # before the run

    @property
    def seconds(self) -> float:
        """How long the robot needs, about."""
        return HOMING + sum(step.seconds for step in self.steps) if self.steps else 0.0

    @property
    def ready(self) -> bool:
        return not any(message.level == "stop" for message in self.messages)

    # ---- volumes

    @property
    def buffer_per_tube(self) -> float:
        """The buffer is 6 times concentrated: 1 part to 5 parts of what is really in the tube."""
        return self.choices.in_tube / 5 if self.choices.buffer == "mix" else 0.0

    @property
    def mixture(self) -> float:
        return self.choices.in_tube + self.buffer_per_tube

    @property
    def to_mix(self) -> float:
        """How much goes up and down to mix."""
        exact = min(LEAST, 0.8 * self.mixture)                  # with less the pipette is not exact, and with all of it the tip would draw air
        return min(max(self.mixture * MIX_SHARE, exact), MOST_TO_MIX)

    @property
    def ladder_volume(self) -> float:
        return min(self.choices.to_load, LADDER_WELL_HOLDS)

    @property
    def in_buffer_strip(self) -> float:
        """In each of its 8 tubes."""
        return self.choices.strips * self.buffer_per_tube + max(SPARE_IN_BUFFER_STRIP, self.choices.strips * SPARE_FOR_A_STRIP)

    @property
    def buffer_portions(self) -> list[float]:
        """One tube of the buffer strip is filled in equal portions that fit into the tip."""
        count = self.portions
        return [self.in_buffer_strip / count] * count

    @property
    def portions(self) -> int:
        return math.ceil(self.in_buffer_strip / BUFFER_PORTION)

    @property
    def buffer_needed(self) -> float:
        """In the buffer tube at the beginning, at least."""
        return 8 * self.in_buffer_strip + LEFT_IN_BUFFER_TUBE

    def ladder_needed(self, ladder: str) -> float:
        ends = sum(step.ladder == ladder and step.at == "end" for step in self.steps)
        starts = sum(step.ladder == ladder and step.at == "start" for step in self.steps)
        return ends * self.ladder_volume + starts * self.start_ladder_volume + LEFT_IN_LADDER_TUBE

    @property
    def start_ladder_volume(self) -> float:
        """Into the empty tube of a strip. From there as much goes into the gel as of a sample."""
        return self.choices.to_load + LEFT_OF_START_LADDER

    @property
    def start_ladder_portions(self) -> list[float]:
        count = math.ceil(self.start_ladder_volume / BUFFER_PORTION)
        return [self.start_ladder_volume / count] * count

    def seconds_for(self, kind: str, mixed_before: bool = False, at: str | None = None) -> float:
        load = self.choices.to_load
        if at == "start":
            return TAKE_AND_THROW + len(self.start_ladder_portions) * ONE_TRANSFER + 2 * self.start_ladder_volume / FLOW
        if kind == "buffer":
            return TAKE_AND_THROW + 8 * (self.portions * ONE_TRANSFER + 2 * self.in_buffer_strip / FLOW)
        if kind == "ladder":
            return LADDER_WAYS + self.ladder_volume / FLOW + self.ladder_volume / INTO_THE_GEL
        mixing = BUFFER_WAYS + 2 * (self.buffer_per_tube + MIX_CYCLES * self.to_mix) / FLOW if self.buffer_per_tube and not mixed_before else 0
        if kind == "mix":
            return MIX_WAYS + mixing + AIR / FLOW
        return SAMPLE_WAYS + (AIR + load) / FLOW + load / INTO_THE_GEL + mixing

    def to_json(self) -> dict:
        """The same for the page."""
        from .for_page import to_json
        return to_json(self)


# ---- which sample goes where

def gels_for(strips: int) -> int:
    return 1 if strips <= STRIPS_ON_A_GEL else 2


def samples_of(strip: int) -> list[int]:
    """The 8 numbers on the rack, from the front to the back: strip 1 is 1, 3 ... 15, strip 2 is 2, 4 ... 16, strip 3 is 17, 19 ... 31."""
    rack, right = divmod(strip - 1, 2)
    return [16 * rack + right + 1 + 2 * place for place in range(8)]


def place_of(sample: int) -> tuple[int, int, int]:
    """(gel, line, well): simply one after the other."""
    line, well = divmod(sample - 1, WELLS_IN_A_LINE)
    return (*LINES[line], well + 1)


def number_of(gel: int, line: int, well: int) -> int:
    """The sample that belongs into this well."""
    return LINES.index((gel, line)) * WELLS_IN_A_LINE + well


def loads_of(strips: int) -> list[tuple[int, str | None]]:
    """(strip, half) in the order of loading, so that each line fills from its front to its back."""
    loads = []
    for first in range(1, strips + 1, STRIPS_ON_A_GEL):
        order = [(0, None), (1, None), (2, "front"), (3, "front"), (2, "back"), (3, "back"), (4, None), (5, None)]
        loads += [(first + more, half) for more, half in order if first + more <= strips]
    return loads


# ---- the plan

def read_choices(words: dict[str, str]) -> Choices:
    """From texts, as a page or a command line has them: strips, in_tube, to_load, buffer; ladders="ladder_1,none" for the lines 1-1, 1-2, 2-1, 2-2
    in this order, or one by one ladder_1_1 to ladder_2_2 (gel, line); in the same way ladders_start, or ladder_start_1_1 to ladder_start_2_2. What is not there is as normal. What is no number becomes 0, and make_plan
    says then what is wrong with it."""
    names = {"strips", "in_tube", "to_load", "buffer", "ladders", "ladders_start"}
    names |= {f"{end}_{gel}_{line}" for gel, line in LINES for end in ("ladder", "ladder_start")}
    if unknown := words.keys() - names:
        raise ValueError(f"there is no choice {', '.join(sorted(unknown))}")
    normal = Choices()

    def ladders(together: str, single: str) -> dict[str, str]:
        found = dict(zip((f"{gel}-{line}" for gel, line in LINES), words[together].split(","))) if words.get(together) else {}
        return found | {f"{gel}-{line}": words[name] for gel, line in LINES if (name := f"{single}_{gel}_{line}") in words}
    strips = number(words.get("strips", normal.strips))
    return Choices(int(strips) if strips == int(strips) else 0, number(words.get("in_tube", normal.in_tube)), number(words.get("to_load", normal.to_load)),
                   words.get("buffer", normal.buffer), normal.ladders | ladders("ladders", "ladder"),
                   normal.ladders_start | ladders("ladders_start", "ladder_start"))


def number(text) -> float:
    try:
        value = float(str(text).replace(",", "."))
    except ValueError:
        return 0.0
    return value if math.isfinite(value) and value > 0 else 0.0


def make_plan(choices: Choices, tips: Tips) -> Plan:
    """Always a plan, also if something is wrong with the choices: then it is not `ready`, and `messages` says why."""
    choices = replace(choices, strips=choices.strips if type(choices.strips) is int else 0, in_tube=number(choices.in_tube), to_load=number(choices.to_load))
    messages = messages_about(choices)
    steps = []
    if not any(message.field in ("strips", "ladders", "ladders_start", "buffer") for message in messages):       # otherwise there is nothing to draw
        steps = steps_for(choices, NextTips(Tips()))                # with two new racks, so the page can always show where everything goes
        too_few = messages_about_tips(choices, steps, tips)
        messages += too_few
        if not too_few:
            steps = steps_for(choices, NextTips(tips))
    return Plan(choices, steps, messages, {slot: tips.gone(slot) for slot in (STRIP_TIPS, SINGLE_TIPS)})


def steps_for(choices: Choices, tips: NextTips) -> list[Step]:
    steps, plan = [], Plan(choices, [], [], {})                     # for its volumes

    def add(kind: str, text: str, slot: int, names: list[str], **more) -> None:
        seconds = plan.seconds_for(kind, more.get("mixed_before", False), more.get("at"))
        steps.append(Step(len(steps) + 1, kind, text, names, slot, seconds=seconds, **more))
    if choices.buffer == "mix":
        add("buffer", f"Fill the buffer strip: {plan.in_buffer_strip:g} µL of loading buffer into each of its 8 tubes", SINGLE_TIPS, tips.single())
    loads = loads_of(choices.strips)
    lines = [line for line in LINES if any(place_of(sample)[:2] == line for strip, half in loads for sample in half_of(strip, half))]
    for gel, line in lines:
        if (ladder := choices.ladder(gel, line)) != "none":
            add("ladder", f"Load {plan.ladder_volume:g} µL of {LADDER_NAMES[ladder]} beside line {line} of gel {gel}", SINGLE_TIPS, tips.single(),
                gel=gel, line=line, ladder=ladder, at="end")
    for strip, half in loads:
        samples = half_of(strip, half)
        gel, line, _ = place_of(samples[0])
        what = f"strip {strip}" if half is None else f"the {half} half of strip {strip}"
        next_tips, where = (tips.half_strip if half else tips.strip), dict(strip=strip, half=half, gel=gel, line=line)
        start = choices.empty_tubes.get(samples[0])
        if start:                                                   # a ladder takes the place of the front sample
            if choices.buffer == "mix":                             # with tips of slot 11, so slot 10 is enough for 12 strips
                tip, *others = next_tips(SINGLE_TIPS)               # the back one is left over, and it takes the ladder
                add("mix", f"Mix {what} with {plan.buffer_per_tube:g} µL of buffer: samples {listed(samples[1:])}",
                    SINGLE_TIPS, others, **where)
            add("ladder", f"Put {plan.start_ladder_volume:g} µL of {LADDER_NAMES[start]} into the empty tube {samples[0]} of strip {strip}", SINGLE_TIPS,
                [tip] if choices.buffer == "mix" else tips.single(), **where, ladder=start, at="start")
        doing = f"Mix {what} with {plan.buffer_per_tube:g} µL of buffer and load" if choices.buffer == "mix" and not start else f"Load {what}:"
        text = f"{doing} {choices.to_load:g} µL of samples {samples[0]}, {samples[1]} ... {samples[-1]} into gel {gel}, line {line}"
        if start:
            text = f"Load {what}: {choices.to_load:g} µL of {LADDER_NAMES[start]} and of samples {listed(samples[1:])} into gel {gel}, line {line}"
        add("half" if half else "strip", text, STRIP_TIPS, next_tips(), **where, mixed_before=bool(start) and choices.buffer == "mix",
            wells=[place_of(sample)[2] for sample in reversed(samples)])
    return steps


def listed(samples: list[int]) -> str:
    return f"{samples[0]}, {samples[1]} ... {samples[-1]}" if len(samples) > 3 else ", ".join(map(str, samples))


def half_of(strip: int, half: str | None) -> list[int]:
    """The samples of a strip or of half a strip, from the front to the back."""
    samples = samples_of(strip)
    return {None: samples, "front": samples[:4], "back": samples[4:]}[half]


# ---- what must be changed first, and what one should know

def messages_about(choices: Choices) -> list[Message]:
    found, plan = [], Plan(choices, [], [], {})

    def stop(name: str, text: str) -> None:
        found.append(Message("stop", name, text))

    def warn(name: str, text: str) -> None:
        found.append(Message("warning", name, text))
    if not FEWEST_STRIPS <= choices.strips <= MOST_STRIPS:
        stop("strips", f"Choose {FEWEST_STRIPS} to {MOST_STRIPS} full strips.")
        return found
    if choices.buffer not in ("mix", "in_samples"):
        stop("buffer", "Choose whether the robot mixes the loading buffer in, or whether it is in the samples already.")
    if any(ladder not in LADDERS for ladder in choices.ladders.values()):
        stop("ladders", "For each line choose ladder 1, ladder 2 or none.")
    if any(ladder not in LADDERS for ladder in choices.ladders_start.values()):
        stop("ladders_start", "For the first well of each line choose ladder 1, ladder 2, or none: then the sample stays there.")
    if not choices.in_tube >= LEAST:
        stop("in_tube", f"Say how much is in each tube: at least {LEAST:g} µL.")
    if not choices.to_load >= LEAST:
        stop("to_load", f"Load at least {LEAST:g} µL: the pipette cannot measure less.")
    if found:
        return found

    most = most_in_tube(choices)
    if choices.in_tube > most:
        stop("in_tube", f"With {choices.strips} strips the robot can work with at most {most:g} µL in each tube. Take a part of it into new strips.")
    if choices.to_load > MOST_TO_LOAD:
        stop("to_load", f"A tip holds at most {MOST_TO_LOAD:g} µL here. Load {MOST_TO_LOAD:g} µL or less.")
    elif choices.to_load > plan.mixture + 1e-9:
        inside = f"{choices.in_tube:g} µL of sample and {plan.buffer_per_tube:g} µL of buffer" if plan.buffer_per_tube else f"{choices.in_tube:g} µL"
        stop("to_load", f"In each tube there are only {inside}. Load {plan.mixture:g} µL or less, or put more into the tubes.")
    elif choices.to_load > plan.mixture - LEAST:
        warn("to_load", f"Only {plan.mixture - choices.to_load:.2g} µL would stay in each tube. A tip may then draw air instead of the last drop."
             if plan.mixture - choices.to_load > 1e-9 else "Nothing would stay in the tubes. A tip may then draw air instead of the last drop.")
    if MOST_TO_LOAD >= choices.to_load > WELL_HOLDS and choices.to_load <= plan.mixture + 1e-9:
        warn("to_load", f"A well of the gel holds about {WELL_HOLDS:g} µL. The rest may run over into the next wells.")
    if choices.buffer == "mix" and plan.buffer_per_tube < LEAST:
        warn("in_tube", f"Each tube gets only {plan.buffer_per_tube:g} µL of buffer. Below {LEAST:g} µL the pipette is not exact: "
                        f"take {5 * LEAST:g} µL of sample or more, or mix the buffer in by hand.")
    if choices.buffer == "mix" and WELL_MIXED_UP_TO < choices.in_tube <= most:
        warn("in_tube", f"Mix the buffer in by hand: above {WELL_MIXED_UP_TO:g} µL the tips do not mix well. "
                        "The heavy buffer may stay at the bottom of the tube. Or take a part into new strips.")
    return found


def most_in_tube(choices: Choices) -> float:
    if choices.buffer != "mix":
        return TUBE_HOLDS
    in_strip = min(TUBE_HOLDS, (BUFFER_TUBE_HOLDS - LEFT_IN_BUFFER_TUBE) / 8) - max(SPARE_IN_BUFFER_STRIP, choices.strips * SPARE_FOR_A_STRIP)
    return float(math.floor(5 * min(MOST_TO_LOAD, in_strip / max(choices.strips, 1))))


def messages_about_tips(choices: Choices, steps: list[Step], tips: Tips) -> list[Message]:
    """One for each rack that has too few left. `steps`: as with new racks."""
    found = []

    def stop(slot: int, text: str) -> None:
        found.append(Message("stop", "tips", f"{text} Put a new rack into slot {slot} and press \"New rack\".", slot))
    left = tips.columns_left(sum(step.kind == "half" for step in steps))
    if left < choices.strips:
        stop(STRIP_TIPS, f"This run needs {choices.strips} full columns of tips, and the rack in slot {STRIP_TIPS} has {left} left.")
    needed, left = sum(len(step.tips) for step in steps if step.slot == SINGLE_TIPS), 96 - len(tips.gone(SINGLE_TIPS))
    try:
        steps_for(choices, NextTips(Tips({SINGLE_TIPS: tips.gone(SINGLE_TIPS)})))
    except NoTips:
        stop(SINGLE_TIPS, f"This run needs {needed} single tip{'s' * (needed > 1)}, and the rack in slot {SINGLE_TIPS} has {left} left." if left < needed else
             f"This run mixes buffer with 8 tips side by side, and the {left} tips that are left in slot {SINGLE_TIPS} do not stand so.")
    return found
