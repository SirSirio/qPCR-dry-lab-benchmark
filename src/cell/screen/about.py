"""What the info window of the viewer says about a machine or a plate, for people who learn to work with the lab.

    about(state)        # `state`: what Lab.state() says  ->  name in the tree -> title, product, now, plates, what one can write

The lines to write are real ones: a test runs each of them in a lab.
"""

from dataclasses import dataclass

MOVE = 'await lab.move("P1", "{place}")'


@dataclass(frozen=True)
class Machine:
    title: str
    product: str
    about: str
    machine: str = ""               # its name in the lab, if it is not the one in the tree
    lines: tuple[str, ...] = ()     # what one can write in an experiment


MACHINES = {
    "incubator": Machine("Incubator", "Thermo Scientific Cytomat 2 C450-LiN", "Keeps plates warm in its slots, and hands them out by itself.",
                         lines=(MOVE.format(place="incubator"),)),
    "cold": Machine("Cold store", "Thermo Scientific Cytomat 2 C425-LiN", "Keeps plates cool in its slots, and hands them out by itself.",
                    lines=(MOVE.format(place="cold"),)),
    "centrifuge": Machine("Centrifuge", "HighRes Biosolutions MicroSpin", "Spins two plates. The door belongs to the move, so you do not open it yourself.",
                          lines=(MOVE.format(place="centrifuge.bucket1"), "await lab.centrifuge.spin(g=300, duration=60)")),
    "robot": Machine("Pipetting robot", "Hamilton Microlab STARlet", "Moves liquids. A plate goes in at robot.in and comes out at robot.out. "
                     "In between, lab.robot.pipette(...) moves the liquids: sample_and_read.py shows how.",
                     lines=(MOVE.format(place="robot.in"), 'await lab.robot.take_in("P1")', 'await lab.robot.put_out("P1")')),
    "camera_reader": Machine("Picture reader", "Agilent BioTek Cytation 5", "Photographs all 96 wells of a plate.",
                             lines=(MOVE.format(place="camera_reader"), 'await lab.camera_reader.picture("P1")')),
    "tecan": Machine("Tecan reader", "Tecan Infinite M Plex", "Measures the light of all wells of a plate.",
                     lines=(MOVE.format(place="tecan"), 'await lab.tecan.measure("P1")')),
    "sealer": Machine("Sealer", "Azenta a4S", "Welds a film onto a plate.", lines=(MOVE.format(place="sealer"), 'await lab.sealer.seal("P1")')),
    "capper": Machine("Capper", "Azenta FluidX IntelliXcap 96", "Takes the caps off a rack of 96 tubes, and puts them on again. In your file a rack is a \"plate\" with a name, too.",
                      lines=('await lab.move("R1", "capper")', 'await lab.capper.open("R1")', 'await lab.capper.close("R1")')),
    "freezer": Machine("Freezer", "Liconic STX44-DF", "Keeps plates frozen in its slots.",
                       lines=(MOVE.format(place="freezer"), 'await lab.freezer.store("P1")', 'await lab.freezer.fetch("P1")')),
    "plate_stacker": Machine("Plate stacker", "Agilent BenchCel 4R", "Has new, empty plates, and hands out one at a time.", machine="stacker",
                             lines=("new = await lab.stacker.next()", 'await lab.move(new, "tecan")')),
    "arm": Machine("Robot arm", "Brooks PreciseFlex 400 on a rail", "Carries plates between all machines. It comes by itself when you move a plate.",
                   lines=(MOVE.format(place="tecan"),)),
}
THINGS = {
    "cooler": Machine("Cooler of the cold store", "Lauda thermostat", "Sends cool water through the wall of the cold store. It works by itself."),
    "waste_bin": Machine("Waste bin", "", "Plates that nobody needs any more.", lines=(MOVE.format(place="waste"),)),
    "power_cabinet": Machine("Power cabinet", "", "The electric supply of the container."),
    "rail": Machine("Rail of the arm", "", "The arm rides on it to all machines."),
}


def about(state: dict) -> dict[str, dict]:
    """`state` may be empty, before the lab has answered."""
    plates, machines = state.get("plates", {}), state.get("machines", {})
    told = {}
    for name, one in (MACHINES | THINGS).items():
        lab_name = one.machine or name
        here = {plate: where["place"].partition(".")[2] for plate, where in plates.items() if where["place"].partition(".")[0] == lab_name}
        told[name] = {"title": one.title, "product": one.product, "about": one.about, "lines": list(one.lines),
                      "now": _now(machines.get(lab_name, {}).get("state", "")),
                      "plates": [plate + (f" ({_words(inside)})" if inside else "") for plate, inside in here.items()] if name in MACHINES else None}
    for plate, where in plates.items():
        told[plate] = {"title": f"Plate {plate}", "product": "", "about": "A plate with 96 wells.", "plates": None,
                       "now": f"{'Probably at' if not where['certain'] else 'At'} {where['place']}. {where['minutes_outside']:.1f} minutes outside of an incubator so far.",
                       "lines": [f'await lab.move("{plate}", "tecan")']}
    return told


def _now(state: str) -> str:
    return {"": "", "ready": "Ready"}.get(state, state[:1].upper() + state[1:])


def _words(inside: str) -> str:
    """slot3 -> slot 3"""
    return inside.rstrip("0123456789") + " " + inside[len(inside.rstrip("0123456789")):] if inside[-1:].isdigit() else inside
