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
"""

import math
from dataclasses import asdict, dataclass, field, replace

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
TUBE_HOLDS = 200.0              # a tube of a strip
BUFFER_TUBE_HOLDS = 1400.0
MIX_SHARE, MOST_TO_MIX = 0.6, 18.0      # so much of the mixture goes up and down
LEFT_IN_BUFFER_TUBE = 160.0     # below the place where the tip draws: it stays high in that tube, see table.py
LEFT_IN_LADDER_TUBE = 30.0
MIX_CYCLES = 5

# ---- times, in seconds. The plunger's speeds are the real ones; the ways between were measured in the 3D lab, which moves as fast as a real OT-2
FLOW, INTO_THE_GEL = 7.6, 1.0           # µL/s, and so slowly into the gel, or the sample would swirl out of its well
HOMING, TAKE_AND_THROW, ONE_TRANSFER = 10.6, 9.9, 3.4       # the ways for one tip, and for one portion of buffer
LADDER_WAYS, SAMPLE_WAYS, BUFFER_WAYS = 15.3, 16.4, 2.1     # the last one: the ways that mixing with buffer adds


@dataclass(frozen=True)
class Choices:
    strips: int = 6
    in_tube: float = 10.0                       # µL in each tube when the person puts the strips on the deck
    to_load: float = 6.0                        # µL into each well of the gel, sample and buffer together
    buffer: str = "mix"                         # "mix": the robot adds loading buffer. "in_samples": it is in the tubes already
    ladders: dict[str, str] = field(default_factory=lambda: {f"{gel}-{line}": "ladder_1" for gel, line in LINES})    # "gel-line" -> which

    def ladder(self, gel: int, line: int) -> str:
        return self.ladders.get(f"{gel}-{line}", "none")


@dataclass(frozen=True)
class Message:
    level: str                                  # "stop": the run does not begin. "warning": it does
    field: str                                  # the choice that it is about, or "tips"
    text: str


@dataclass(frozen=True)
class Step:
    n: int
    kind: str                                   # buffer, ladder, strip, half
    text: str
    tips: list[str]                             # names of the spots, from the back to the front
    slot: int                                   # of the tip rack
    strip: int | None = None
    half: str | None = None                     # front, back
    gel: int | None = None
    line: int | None = None
    wells: list[int] = field(default_factory=list)      # numbers in the line, from the back to the front, one for each tip
    ladder: str | None = None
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
        return min(max(self.mixture * MIX_SHARE, LEAST), MOST_TO_MIX)

    @property
    def ladder_volume(self) -> float:
        return min(self.choices.to_load, LADDER_WELL_HOLDS)

    @property
    def in_buffer_strip(self) -> float:
        """In each of its 8 tubes."""
        return self.choices.strips * self.buffer_per_tube + SPARE_IN_BUFFER_STRIP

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
        return sum(step.ladder == ladder for step in self.steps) * self.ladder_volume + LEFT_IN_LADDER_TUBE

    def seconds_for(self, kind: str) -> float:
        load = self.choices.to_load
        if kind == "buffer":
            return TAKE_AND_THROW + 8 * (self.portions * ONE_TRANSFER + 2 * self.in_buffer_strip / FLOW)
        if kind == "ladder":
            return LADDER_WAYS + self.ladder_volume / FLOW + self.ladder_volume / INTO_THE_GEL
        mixing = BUFFER_WAYS + 2 * (self.buffer_per_tube + MIX_CYCLES * self.to_mix) / FLOW if self.buffer_per_tube else 0
        return SAMPLE_WAYS + (AIR + load) / FLOW + load / INTO_THE_GEL + mixing

    # ---- for the page

    def to_json(self) -> dict:
        """What the page draws. `order` of a well and `n` of a step are the same number. A step for a ladder has no `wells`, but `line_of_ladder`."""
        choices, filled = self.choices, {(step.gel, step.line, well): step for step in self.steps if step.strip for well in step.wells}
        wells = []
        for gel in range(1, gels_for(choices.strips) + 1):
            for line in (1, 2):
                for well in range(1, WELLS_IN_A_LINE + 1):
                    step = filled.get((gel, line, well))
                    wells.append({"gel": gel, "line": line, "well": well, "sample": number_of(gel, line, well) if step else None,
                                  "strip": step.strip if step else None, "order": step.n if step else None})
        ladder_at = {(step.gel, step.line): step.ladder for step in self.steps if step.kind == "ladder"}
        return {
            "choices": asdict(choices),
            "wells": wells,
            "ladders": [{"gel": gel, "line": line, "ladder": ladder_at.get((gel, line))} for gel in range(1, gels_for(choices.strips) + 1) for line in (1, 2)],
            "steps": [{"n": step.n, "text": step.text, "kind": step.kind, "strip": step.strip, "half": step.half,
                       "wells": [[step.gel, step.line, well] for well in step.wells], "tips": [[str(step.slot), name] for name in step.tips],
                       "seconds": round(step.seconds, 1), "ladder": step.ladder,
                       "line_of_ladder": [step.gel, step.line] if step.kind == "ladder" else None} for step in self.steps],
            "volumes": {"buffer_per_tube": round(self.buffer_per_tube, 2), "mixture": round(self.mixture, 2),
                        "left_in_tube": round(max(self.mixture - choices.to_load, 0), 2), "to_load": choices.to_load, "ladder": round(self.ladder_volume, 2)},
            "tips": {str(slot): {"used": self.tips_gone[slot], "now": [name for step in self.steps if step.slot == slot for name in step.tips]}
                     for slot in (STRIP_TIPS, SINGLE_TIPS)},
            "deck": self.deck(),
            "seconds": round(self.seconds),
            "messages": [asdict(message) for message in self.messages],
            "ready": self.ready}

    def deck(self) -> list[dict]:
        """What the person puts on the deck before Start."""
        choices, found = self.choices, []

        def put(slot: int, what: str, amount: str) -> None:
            found.append({"what": what, "amount": amount, "slot": slot})
        for gel in range(1, gels_for(choices.strips) + 1):
            put(gel, f"Gel {gel}", "the wells empty")
        for strip in range(1, choices.strips + 1):
            first, last = samples_of(strip)[0], samples_of(strip)[-1]
            text = f"Strip {strip}: samples {first}, {first + 2} ... {last}"
            if strip > STRIPS_ON_A_GEL:                                 # the same three racks are printed for both slots
                text += f" (on the rack: {first - 48}, {first - 46} ... {last - 48})"
            put(7 if strip <= STRIPS_ON_A_GEL else 8, text, f"{choices.in_tube:g} µL in each tube")
        if choices.buffer == "mix":
            put(7, "Buffer strip", "8 empty tubes")
            put(7, "Tube of loading buffer (6x)", f"at least {math.ceil(self.buffer_needed / 10) * 10} µL")
        for ladder, name in LADDER_NAMES.items():
            if any(step.ladder == ladder for step in self.steps):
                put(7, f"Tube of {name}", f"at least {math.ceil(self.ladder_needed(ladder) / 5) * 5} µL")
        return found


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
    in this order, or one by one ladder_1_1 to ladder_2_2 (gel, line). What is not there is as normal. What is no number becomes 0, and make_plan
    says then what is wrong with it."""
    names = {"strips", "in_tube", "to_load", "buffer", "ladders"} | {f"ladder_{gel}_{line}" for gel, line in LINES}
    if unknown := words.keys() - names:
        raise ValueError(f"there is no choice {', '.join(sorted(unknown))}")
    normal, ladders = Choices(), {}
    if words.get("ladders"):
        ladders = dict(zip((f"{gel}-{line}" for gel, line in LINES), words["ladders"].split(",")))
    ladders |= {f"{gel}-{line}": words[name] for gel, line in LINES if (name := f"ladder_{gel}_{line}") in words}
    strips = number(words.get("strips", normal.strips))
    return Choices(int(strips) if strips == int(strips) else 0, number(words.get("in_tube", normal.in_tube)), number(words.get("to_load", normal.to_load)),
                   words.get("buffer", normal.buffer), normal.ladders | ladders)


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
    if not any(message.field in ("strips", "ladders", "buffer") for message in messages):       # otherwise there is nothing to draw
        try:
            steps = steps_for(choices, NextTips(tips))
        except NoTips as error:
            steps = steps_for(choices, NextTips(Tips()))            # so the page can still show where everything goes
            messages.append(message_about_tips(error.slot, steps, tips))
    return Plan(choices, steps, messages, {slot: tips.gone(slot) for slot in (STRIP_TIPS, SINGLE_TIPS)})


def steps_for(choices: Choices, tips: NextTips) -> list[Step]:
    steps, plan = [], Plan(choices, [], [], {})                     # for its volumes

    def add(kind: str, text: str, slot: int, names: list[str], **more) -> None:
        steps.append(Step(len(steps) + 1, kind, text, names, slot, seconds=plan.seconds_for(kind), **more))
    if choices.buffer == "mix":
        add("buffer", f"Fill the buffer strip: {plan.in_buffer_strip:g} µL of loading buffer into each of its 8 tubes", SINGLE_TIPS, tips.single())
    loads = loads_of(choices.strips)
    lines = [line for line in LINES if any(place_of(sample)[:2] == line for strip, half in loads for sample in half_of(strip, half))]
    for gel, line in lines:
        if (ladder := choices.ladder(gel, line)) != "none":
            add("ladder", f"Load {plan.ladder_volume:g} µL of {LADDER_NAMES[ladder]} beside line {line} of gel {gel}", SINGLE_TIPS, tips.single(),
                gel=gel, line=line, ladder=ladder)
    for strip, half in loads:
        samples = half_of(strip, half)
        gel, line, _ = place_of(samples[0])
        what = f"strip {strip}" if half is None else f"the {half} half of strip {strip}"
        doing = f"Mix {what} with {plan.buffer_per_tube:g} µL of buffer and load" if choices.buffer == "mix" else f"Load {what}:"
        text = f"{doing} {choices.to_load:g} µL of samples {samples[0]}, {samples[1]} ... {samples[-1]} into gel {gel}, line {line}"
        add("half" if half else "strip", text, STRIP_TIPS, tips.half_strip() if half else tips.strip(), strip=strip, half=half, gel=gel, line=line,
            wells=[place_of(sample)[2] for sample in reversed(samples)])
    return steps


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
    return found


def most_in_tube(choices: Choices) -> float:
    if choices.buffer != "mix":
        return TUBE_HOLDS
    in_strip = min(TUBE_HOLDS, (BUFFER_TUBE_HOLDS - LEFT_IN_BUFFER_TUBE) / 8) - SPARE_IN_BUFFER_STRIP
    return float(math.floor(5 * min(MOST_TO_LOAD, in_strip / choices.strips)))


def message_about_tips(slot: int, steps: list[Step], tips: Tips) -> Message:
    needed = sum(len(step.tips) for step in steps if step.slot == slot)
    left = 96 - len(tips.gone(slot))
    if slot == STRIP_TIPS:
        text = f"This run needs {needed // 8} full columns of tips, and the rack in slot {slot} has too few left ({left} tips)."
    else:
        text = f"This run needs {needed} single tip{'s' * (needed > 1)}, and the rack in slot {slot} has {left} left."
    return Message("stop", "tips", f"{text} Put a new rack into slot {slot} and press \"New rack\".")
