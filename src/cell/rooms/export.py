"""Makes g.json and f.json from the layout of the room and the arm's checked ways.

Run after a change of the layout or of the ways:  python -m src.cell.rooms.export

The machines stand where their 3D models say, see machines.py. Everything else in the cell reads only the two finished files. A layout calls a second way to put a plate
down "NAME, plate turned"; here both belong to one place with two grips.
"""

import json
import pathlib

from . import machines
from . import room as arm
from .room import HERE, VERSIONS

ROOT = HERE.parents[2]
LAYOUTS = ROOT / "prototypes" / "container-room"
WAYS = ROOT / "src" / "cell" / "screen" / "page" / "plan"
TURNED = ", plate turned"

STATIONS = {        # name in code -> station in the layout
    "incubator": "Cytomat warm, above",
    "cold": "Cytomat cold, below",
    "centrifuge.bucket1": "MicroSpin",
    "centrifuge.bucket2": "MicroSpin",
    "robot.in": "pipetting robot, spot A",
    "robot.out": "pipetting robot, spot B",
    "camera_reader": "Cytation 5",
    "tecan": "Tecan reader",
    "sealer": "Sealer a4S",
    "capper": "IntelliXcap 96",
    "freezer": "Freezer STX44-DF",
    "stacker": "BenchCel nest",
    "waste": "waste bin",
    "rescue": "rescue place, front",
    "turn.left": "turning place, left",
    "turn.middle": "turning place, middle",
    "turn.right": "turning place, right",
}
# Ways that the layout script allowed, but it did not look at the plate that stands at the place itself. The collision check
# (docs/plr-collisions.md) found that a finger hits this plate when the arm swings in or out: 1 mm deep at rail 80, 11 mm at 160.
HIT_THE_PLATE = {("turn.middle", "long"): (80, 160)}        # place and grip -> positions of the rail
# The gripper swings in front of the warm incubator there. The layout script kept a space of 250 mm free for its hand-over place, but the
# real station reaches 40 mm further down (src/plr_models/cytomat), and the gripper would go 28 mm deep into it.
HIT_THE_STATION = {("camera_reader", "long"): (320,)}
# The drawing lays the plate at the stacker across the room. The robot of the BenchCel holds a plate only along its own long side, so it lies along
# the room, and the same ways of the arm end with its jaws on the other two sides.
PLATE_LIES = {("stacker", "short"): "long"}                 # place and grip in the drawing -> grip
SAME_SPOT = {"g": {}, "f": {"robot.out": "robot.in"}}       # room F has one nest at the pipetting robot


def build(version: str) -> dict:
    """The content of one room file."""
    layout = _read(LAYOUTS / f"layout_{version}.json")
    ways = _read(WAYS / f"paths_{version}.json")
    _check_arm(layout)
    stations = dict(STATIONS)
    for name in SAME_SPOT[version]:
        del stations[name]
    if version == "f":
        stations["robot.in"] = "STARlet nest"
        del stations["camera_reader"]
    spots = {name: _spot(station, layout, ways) for name, station in stations.items()}
    for (name, grip), rails in (HIT_THE_PLATE | HIT_THE_STATION).items():
        if name not in spots:           # room F: the arm does not go to the camera reader
            continue
        spots[name]["grips"][grip] = [way for way in spots[name]["grips"][grip] if way["rail"] not in rails]
    for (name, grip), true_grip in PLATE_LIES.items():
        spots[name]["grips"][true_grip] = spots[name]["grips"].pop(grip)
    if version == "f":
        spots["camera_reader"] = _reader_beside_the_robot(layout)
    return {"note": "Made by src/cell/rooms/export.py, do not edit. mm and degrees. Positions are our proposal (estimate).",
            "version": version, "fold": ways["home"], "same_spot": SAME_SPOT[version], "spots": spots,
            "size": [layout["room"][side] for side in "LWH"],
            "boxes": machines.fit(version, spots, {box["id"]: [box[side] for side in "xyzwdh"] for box in layout["boxes"] if box["kind"] == "solid"})}


def _spot(station: str, layout: dict, ways: dict) -> dict:
    names = (station, station + TURNED)
    entries = [entry for entry in layout["stations"] if entry["station"] in names]
    seats = {(*entry["plate_centre"], entry["seat_height"]) for entry in entries}
    if len(seats) != 1:
        raise ValueError(f"{station}: expected one position in the layout, found {sorted(seats)}")
    x, y, seat = seats.pop()
    grips = {}
    for path in ways["paths"]:
        if path["station"] in names:
            grips.setdefault(path["grip"].split()[0], []).extend(        # "long sides" -> "long"
                {"rail": way["s"] - arm.CARRIAGE_START, "joints": way["way"], "inward": path["dir"]}
                for way in path["ways"])
    if not grips or not all(grips.values()):
        raise ValueError(f"{station}: no checked way of the arm")
    return {"x": x, "y": y, "seat": seat, "grips": grips}


def _reader_beside_the_robot(layout: dict) -> dict:
    """Room F: the picture reader's tray, which only the pipetting robot's own gripper reaches.

    It is no station of the arm, so its place comes from the drawing, as in the page (app.js, OWN).
    """
    box = {box["id"]: box for box in layout["boxes"]}
    reader, tray = box["cytation5"], box["reader_tray"]
    return {"x": reader["x"] + reader["w"] + 67, "y": tray["y"] + tray["d"] / 2, "seat": tray["z"] + tray["h"], "grips": {}}


def _check_arm(layout: dict) -> None:
    """room.py holds the arm's sizes as constants; they must be those of the layout."""
    rail, links = layout["rail"], layout["arm"]
    found = (links["L1"], links["L2"], links["tool"], sum(rail["shoulder_x"]) / 2, rail["y"])
    expected = (arm.UPPER_ARM, arm.FOREARM, arm.TOOL, arm.CARRIAGE_START, arm.RAIL_Y)
    if found != expected:
        raise ValueError(f"the layout has another arm: {found}, room.py has {expected}")


def _read(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    for version in VERSIONS:
        text = json.dumps(build(version), indent=1)
        (HERE / f"{version}.json").write_text(text + "\n", encoding="utf-8", newline="\n")
        print(f"{version}.json: {len(text) // 1024} KiB")


if __name__ == "__main__":
    main()
