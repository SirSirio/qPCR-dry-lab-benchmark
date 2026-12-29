"""What is where at the end, truly, and what is in the tips now: for the page and for the terminal."""

from .liquids import AIR

SEEN = 0.05         # uL: less would stand there as 0


def amount(volume: float) -> str:
    """5, 935.4: more is not worth a look."""
    return f"{round(volume, 1):g}"


def table(lab) -> list[dict]:
    """One row for each strip, tube and lane that holds something: thing, how many tubes, uL in each, what it is. The gels come first."""
    rows: dict[str, list] = {}
    for name, vessel in lab.world.vessels.items():
        if vessel.volume >= SEEN:
            rows.setdefault(lab.protocol.in_table(name), []).append(vessel)
    found = []
    for thing, vessels in rows.items():
        volumes = [vessel.volume for vessel in vessels]
        least, most = amount(min(volumes)), amount(max(volumes))
        what = dict.fromkeys(lab.protocol.liquids[liquid].short for vessel in vessels
                             for liquid in sorted(vessel.liquids, key=vessel.liquids.get, reverse=True))
        found.append({"thing": thing, "count": len(vessels), "volume": least if least == most else f"{least} to {most}",
                      "what": " + ".join(what), "gel": thing.startswith("gel")})
    return sorted(found, key=lambda row: not row["gel"])


def in_the_tips(lab) -> str:
    """8 tips, in each: 5 uL sample + buffer, and 1 uL of air"""
    tips = [tip for pipette in lab.machine.pipettes.values() for tip in list(pipette.tips.values())]
    if not tips:
        return "No tips on the pipette"
    many = f"{len(tips)} tip{'s' * (len(tips) != 1)}"
    layers = list(lab.world.of(tips[0]).layers)
    air = sum(layer.get(AIR, 0) for layer in layers)
    mixture: dict[str, float] = {}
    for layer in layers:
        for liquid, volume in layer.items():
            if liquid != AIR:
                mixture[liquid] = mixture.get(liquid, 0) + volume
    whole = sum(mixture.values())
    if whole + air < SEEN:
        return f"{many}, empty"
    each = ", in each" if len(tips) > 1 else ""
    if whole < SEEN:
        return f"{many}{each}: {amount(air)} \u00b5L of air"
    what = " + ".join(lab.protocol.liquids[liquid].short for liquid, volume in sorted(mixture.items(), key=lambda pair: -pair[1]) if volume >= SEEN)
    return f"{many}{each}: {amount(whole)} \u00b5L {what or 'liquid'}" + (f", and {amount(air)} \u00b5L of air" if air >= SEEN else "")
