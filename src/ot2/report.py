"""What is where at the end, truly, and what is in the tips now: for the page and for the terminal."""

from .liquids import AIR


def table(lab) -> list[dict]:
    """One row for each strip, tube and lane that holds something: thing, how many tubes, uL in each, what it is. The gels come first."""
    rows: dict[str, list] = {}
    for name, vessel in lab.world.vessels.items():
        if vessel.volume > 0.005:
            rows.setdefault(lab.protocol.thing(name), []).append(vessel)
    found = []
    for thing, vessels in rows.items():
        volumes = [vessel.volume for vessel in vessels]
        even = max(volumes) - min(volumes) < 0.01
        what = dict.fromkeys(liquid for vessel in vessels for liquid in sorted(vessel.liquids, key=vessel.liquids.get, reverse=True))
        found.append({"thing": thing, "count": len(vessels), "volume": f"{min(volumes):.4g}" if even else f"{min(volumes):.4g} to {max(volumes):.4g}",
                      "what": " + ".join(lab.protocol.liquids[liquid].name for liquid in what), "gel": thing.startswith("gel")})
    return sorted(found, key=lambda row: not row["gel"])


def in_the_tips(lab) -> str:
    """8 tips, in each: 5 uL PCR sample + Loading buffer, and 1 uL of air above it"""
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
    if whole + air < 0.005:
        return f"{many}, empty"
    each = ", in each" if len(tips) > 1 else ""
    if whole < 0.005:
        return f"{many}{each}: {air:.2g} \u00b5L of air"
    what = " + ".join(lab.protocol.liquids[liquid].name for liquid, volume in sorted(mixture.items(), key=lambda pair: -pair[1]) if volume > 0.005)
    return f"{many}{each}: {whole:.3g} \u00b5L {what or 'liquid'}" + (f", and {air:.2g} \u00b5L of air" if air > 0.005 else "")
