"""The plan as JSON: all that the page draws, so that it has nothing to work out by itself. Names are added here, and never changed.

Worth knowing: `order` of a well and `n` of a step are the same number. A step for a ladder has no `wells`, but `line_of_ladder` and `at`:
    "end"       into the narrow well at the right end of the line
    "start"     into the first well of the line, right after the strip that leaves it free
"""

import math
from dataclasses import asdict

from .plan import (FEWEST_STRIPS, HOMING, LADDER_NAMES, LEAST, LEFT_IN_BUFFER_TUBE, MOST_STRIPS, MOST_TO_LOAD, STRIPS_ON_A_GEL, WELLS_IN_A_LINE, Plan,
                   Step, gels_for, most_in_tube, number_of, samples_of)
from .tips import SINGLE_TIPS, STRIP_TIPS, Tips


def to_json(plan: Plan) -> dict:
    choices, gels = plan.choices, range(1, gels_for(plan.choices.strips) + 1)
    lines = [(gel, line) for gel in gels for line in (1, 2)]
    count, on = 8 * choices.strips - len(choices.left_out), "one gel" if len(gels) == 1 else "two gels"
    return {
        "title": f"{count} samples on {on}" if FEWEST_STRIPS <= choices.strips <= MOST_STRIPS else "",
        "choices": asdict(choices),
        "limits": {"strips": [FEWEST_STRIPS, MOST_STRIPS], "in_tube": [LEAST, most_in_tube(choices)], "to_load": [LEAST, MOST_TO_LOAD]},
        "strips": [place_of_strip(strip, plan) for strip in range(1, STRIPS_ON_A_GEL * len(gels) + 1)],
        "wells": wells(plan, lines),
        "ladders": ladders(plan, lines),
        "steps": steps(plan),
        "volumes": {"buffer_per_tube": round(plan.buffer_per_tube, 2), "mixture": round(plan.mixture, 2),
                    "left_in_tube": round(max(plan.mixture - choices.to_load, 0), 2), "to_load": choices.to_load, "ladder": round(plan.ladder_volume, 2),
                    "ladder_start": choices.to_load},
        "tips": {"10": strip_tips(plan), "11": single_tips(plan)},
        "deck": deck(plan),
        "seconds": round(plan.seconds),
        "messages": [asdict(message) for message in plan.messages],
        "ready": plan.ready}


# ---- the gels and the racks

def place_of_strip(strip: int, plan: Plan) -> dict:
    """`numbers`: from the front to the back. `rack`: 1 to 3, from the left. `empty`: of these the tubes that are not used, because a ladder takes the
    well of that sample."""
    gel, in_slot = 1 + (strip - 1) // STRIPS_ON_A_GEL, (strip - 1) % STRIPS_ON_A_GEL
    return {"strip": strip, "there": strip <= plan.choices.strips, "gel": gel, "slot": 6 + gel, "rack": in_slot // 2 + 1, "side": "right" if in_slot % 2 else "left",
            "numbers": samples_of(strip), "empty": [number for number in samples_of(strip) if number in plan.choices.left_out]}


def wells(plan: Plan, lines: list[tuple[int, int]]) -> list[dict]:
    """`number`: the sample that belongs there, also if the well stays empty. `tube`: its place in the strip, 1 = front. `ladder`: it takes the place of
    the sample, and comes in a step of its own, `order`."""
    ladders = {(step.gel, step.line): step for step in plan.steps if step.at == "start"}
    filled, found = {(step.gel, step.line, well): step for step in plan.steps if step.strip for well in step.wells}, []
    for gel, line in lines:
        for well in range(1, WELLS_IN_A_LINE + 1):
            step, number = filled.get((gel, line, well)), number_of(gel, line, well)
            ladder = ladders.get((gel, line)) if well == 1 else None
            found.append({"gel": gel, "line": line, "well": well, "number": number, "sample": number if step else None, "strip": step and step.strip,
                          "tube": samples_of(step.strip).index(number) + 1 if step else None, "ladder": ladder and ladder.ladder,
                          "order": step.n if step else ladder and ladder.n})
    return found


def ladders(plan: Plan, lines: list[tuple[int, int]]) -> list[dict]:
    """First all right ends ("end"), then all left ends ("start"). `choice`: what the person wants there. `ladder`: what really comes there. `possible`: only
    in lines with samples. At the left end "none" means that the sample stays there."""
    loaded = {(step.gel, step.line, step.at): step.ladder for step in plan.steps if step.kind == "ladder"}
    with_samples = {(step.gel, step.line) for step in plan.steps if step.strip}
    wanted = {"end": plan.choices.ladders, "start": plan.choices.ladders_start}
    return [{"gel": gel, "line": line, "at": at, "ladder": loaded.get((gel, line, at)), "choice": wanted[at].get(f"{gel}-{line}", "none"),
             "possible": (gel, line) in with_samples} for at in ("end", "start") for gel, line in lines]


# ---- the steps

def steps(plan: Plan) -> list[dict]:
    """`starts`: seconds from the beginning of the run; before the first step the robot finds its zero."""
    found, begin = [], HOMING
    for step in plan.steps:
        found.append({"n": step.n, "kind": step.kind, "text": step.text, "short": short(step), "why": why(step), "strip": step.strip, "half": step.half,
                      "wells": [[step.gel, step.line, well] for well in step.wells], "tips": [[str(step.slot), name] for name in step.tips],
                      "ladder": step.ladder, "at": step.at, "line_of_ladder": [step.gel, step.line] if step.kind == "ladder" else None,
                      "starts": round(begin, 1), "seconds": round(step.seconds, 1)})
        begin += step.seconds
    return found


def short(step: Step) -> str:
    if step.kind == "buffer":
        return "Loading buffer into the buffer strip"
    if step.at == "start":
        return f"{LADDER_NAMES[step.ladder].capitalize()} into well {number_of(step.gel, step.line, 1)} of gel {step.gel}"
    what = LADDER_NAMES[step.ladder].capitalize() if step.ladder else f"Strip {step.strip}" + (f", {step.half} half," if step.half else "")
    return f"{what} into gel {step.gel}, line {step.line}"


def why(step: Step) -> str:
    if step.kind == "buffer":
        return "Later all 8 tips can take buffer from it at once."
    if step.at == "start":
        return "Straight from its tube into the well, with the tip that stayed in the rack."
    if step.kind == "ladder":
        return "One tip, into the narrow well at the end of the line."
    if 1 not in step.wells and samples_of(step.strip)[0 if step.half is None else 4] == number_of(step.gel, step.line, 1):
        return f"With {len(step.tips)} tips: well {number_of(step.gel, step.line, 1)} stays free for the ladder."
    if step.strip % 2 == 0:
        return "This strip fills the gaps." if step.kind == "strip" else "This half fills the gaps."
    return {None: "The tips stand twice as far apart as the wells, so this strip takes every second well.",
            "front": "Only 8 wells are left in this line, so the strip is split: its front half ends the line.",
            "back": "The back half of the strip begins the next line."}[step.half]


# ---- the tips

def strip_tips(plan: Plan) -> dict:
    halves = sum(step.kind == "half" for step in plan.steps)
    return {**taken(plan, STRIP_TIPS), "needed": plan.choices.strips if plan.steps else 0, "free": Tips(plan.tips_gone).columns_left(halves), "unit": "columns"}


def single_tips(plan: Plan) -> dict:
    now = taken(plan, SINGLE_TIPS)
    return {**now, "needed": len(now["now"]), "free": Tips(plan.tips_gone).singles_left(), "unit": "tips"}


def taken(plan: Plan, slot: int) -> dict:
    return {"used": plan.tips_gone[slot], "now": [name for step in plan.steps if step.slot == slot for name in step.tips]}


# ---- what the person puts on the deck

def deck(plan: Plan) -> list[dict]:
    """In a good order: from the back of the deck to the front, so nobody reaches over open tubes. `id` stays the same as long as the thing is the same."""
    choices, found = plan.choices, []
    if not plan.steps:
        return found

    def put(name: str, kind: str, slot: int, what: str, amount: str, note: str = "") -> None:
        found.append({"id": name, "kind": kind, "slot": slot, "what": what, "amount": amount, "note": note})

    def at_least(volume: float) -> str:
        return f"{math.ceil(volume / 10) * 10} µL or more"
    put("tips_10", "tips", STRIP_TIPS, "Tips for the strips", f"{choices.strips} columns", "20 µL filter tips")
    if singles := single_tips(plan)["needed"]:
        put("tips_11", "tips", SINGLE_TIPS, "Single tips", f"{singles} tip{'s' * (singles > 1)}", "20 µL filter tips")
    for left in range(1, choices.strips + 1, 2):
        first, both, slot = samples_of(left)[0], left < choices.strips, 7 if left <= STRIPS_ON_A_GEL else 8
        note = f"{choices.in_tube:g} µL in each tube"
        if left_out := [number for number in choices.left_out if first <= number < first + 16]:
            note += f". Tube {left_out[0]} is not used: the ladder takes its place"
        if slot == 8:                                                   # the same three racks are printed for both slots
            note += f". The rack says {first - 48} to {first - 33}"
        put(f"strips_{left}", "strips", slot, f"Samples {first} to {first + 15}" if both else f"Samples {first} to {first + 14}, odd numbers only",
            f"strips {left} and {left + 1}" if both else f"strip {left}", note)
    if plan.buffer_per_tube:
        put("buffer_strip", "buffer_strip", 7, "Buffer strip", "8 empty tubes", "The robot fills it")
        put("buffer", "buffer", 7, "Loading buffer (6x)", at_least(plan.buffer_needed), f"In the back hole. About {LEFT_IN_BUFFER_TUBE:g} µL stay in the tube")
    for (ladder, name), hole in zip(LADDER_NAMES.items(), ("middle", "front")):
        if any(step.ladder == ladder for step in plan.steps):
            put(ladder, "ladder", 7, name.capitalize(), at_least(plan.ladder_needed(ladder)), f"In the {hole} hole")
    for gel in range(1, gels_for(choices.strips) + 1):
        put(f"gel_{gel}", "gel", gel, f"Gel {gel}", "wells empty")
    return found
