"""What the info window says about machines and plates: true names, and lines that one can really write."""

import json
import pathlib

import pytest

from src.cell.screen.about import MACHINES, about
from src.cell.workflow.experiment import Experiment
from src.cell.workflow.rehearsal import Rehearsal

MODELS = pathlib.Path(__file__).parents[1] / "src" / "plr_models"
FOLDERS = {"incubator": "cytomat", "cold": "cytomat/c425", "centrifuge": "microspin", "camera_reader": "cytation5", "tecan": "tecan_infinite",
           "sealer": "a4s_sealer", "capper": "intellixcap96", "freezer": "liconic_stx44", "plate_stacker": "benchcel_4r"}
STATE = {"plates": {"P1": {"place": "cold.slot12", "certain": True, "minutes_outside": 3.21}, "P2": {"place": "stacker", "certain": False, "minutes_outside": 0}},
         "machines": {"sealer": {"state": "sealing P1"}, "cold": {"state": "ready"}, "stacker": {"state": "ready"}}}


def test_every_line_can_be_written_like_this(tmp_path):
    """All of them in one experiment, tried out like every experiment before its run."""
    lines = [line for machine in MACHINES.values() for line in machine.lines]
    lines.insert(1 + next(k for k, line in enumerate(lines) if "lab.move(new," in line), 'await lab.move(new, "waste")')      # out of the way of the next line
    file = tmp_path / "all_lines.py"
    file.write_text('PLATES = {"P1": "incubator", "R1": "cold"}\n\nasync def main(lab):\n' + "".join(f"    {line}\n" for line in lines), encoding="utf-8")
    rehearsal = Rehearsal(Experiment.read(file), "g")
    try:
        rehearsal.run(0)
        assert not rehearsal.why_none and not rehearsal.broken, rehearsal.broken
        assert len(rehearsal.steps) == len(lines)
    finally:
        rehearsal.close()


@pytest.mark.parametrize("machine", FOLDERS)
def test_the_product_is_the_one_of_the_model(machine):
    assert MACHINES[machine].product == json.loads((MODELS / FOLDERS[machine] / "spec.json").read_text(encoding="utf-8"))["name"]


def test_what_happens_now_and_which_plates_are_there():
    told = about(STATE)
    assert told["sealer"]["now"] == "Sealing P1" and told["sealer"]["plates"] == []
    assert told["cold"]["now"] == "Ready" and told["cold"]["plates"] == ["P1 (slot 12)"]
    assert told["plate_stacker"]["plates"] == ["P2"]
    assert told["P1"]["now"] == "At cold.slot12. 3.2 minutes outside of an incubator so far." and told["P2"]["now"].startswith("Probably at stacker")
    assert told["waste_bin"]["plates"] is None
    assert "lab.robot.pipette" in told["robot"]["about"], "the first thing a biologist wants to try"


def test_before_the_lab_has_answered():
    assert about({})["tecan"]["now"] == ""
