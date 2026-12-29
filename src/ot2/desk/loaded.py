"""What is in the gels, truly, while a run goes on or after it was stopped: which wells are full, and which nobody can be sure of."""

FULL = 0.1          # uL: so much may be missing, and a well still counts as full


def in_the_gels(lab, plan) -> dict:
    """{"sure": {"wells": [[gel, line, well], ...], "ladders": [[gel, line], ...]}, "unsure": {the same}, "text": plain words, or ""}

    `lab`: the 3D lab, which knows what is really there. Sure is what has all that the plan gives it. Not sure is the rest of the step that runs, or in
    which the robot was stopped: some of it may be in the tips, on the way, or in the well."""
    volume = {place: lab.world.vessels[name].volume for place, name in lab.protocol.wells.items() if name in lab.world.vessels}
    steps = lab.steps.all[1:]                               # the first one of the lab only switches the robot on
    sure, unsure = _nothing(), _nothing()
    for step, real in zip(plan.steps, steps):
        if real.begin is None:
            break
        if step.kind == "ladder":
            full = volume.get((step.gel, step.line, 0), 0) >= plan.ladder_volume - FULL
            if full or real.end is None or real.status == "failed":
                (sure if full else unsure)["ladders"].append([step.gel, step.line])
        for well in step.wells:
            full = volume.get((step.gel, step.line, well), 0) >= plan.choices.to_load - FULL
            if full or real.end is None or real.status == "failed":
                (sure if full else unsure)["wells"].append([step.gel, step.line, well])
    return {"sure": sure, "unsure": unsure, "text": in_words(sure, unsure, len([one for one in plan.steps if one.kind == "ladder"]))}


def in_words(sure: dict, unsure: dict, ladders: int) -> str:
    def words(some: dict) -> str:
        places = [f"gel {gel}, line {line}" for gel, line in some["ladders"]]
        ladder = [] if not places else ["all ladders" if len(places) == ladders > 1 else "the ladder of " + " and of ".join(places)]
        numbers = sorted(sample_in(*well) for well in some["wells"])
        return " and ".join(ladder + ([f"sample{'s' * (len(numbers) > 1)} {ranges(numbers)}"] if numbers else []))
    parts = [f"In the gel: {words(sure)}."] if any(sure.values()) else []
    return " ".join(parts + ([f"Not sure: {words(unsure)}."] if any(unsure.values()) else []))


def sample_in(gel: int, line: int, well: int) -> int:
    return 48 * (gel - 1) + 24 * (line - 1) + well


def ranges(numbers: list[int]) -> str:
    """1 to 16; 17 to 23, only odd numbers; 1 to 16 and 17 to 23, only odd numbers."""
    parts, k = [], 0
    while k < len(numbers):
        one, two = _run(numbers, k, 1), _run(numbers, k, 2)
        if one >= two or two < 3:
            if one > 1 and _run(numbers, k + one - 1, 2) >= 3:      # 1 ... 16, 17, 19, 21, 23: the 17 belongs to the others
                one -= 1
            parts.append(f"{numbers[k]} to {numbers[k + one - 1]}" if one > 1 else f"{numbers[k]}")
            k += one
        else:
            parts.append(f"{numbers[k]} to {numbers[k + two - 1]}, only {'odd' if numbers[k] % 2 else 'even'} numbers")
            k += two
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def _run(numbers: list[int], k: int, step: int) -> int:
    """So many of them follow each other in this distance, from number k on."""
    count = 1
    while k + count < len(numbers) and numbers[k + count] - numbers[k + count - 1] == step:
        count += 1
    return count


def _nothing() -> dict:
    return {"wells": [], "ladders": []}
