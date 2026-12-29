"""The lines of a script in the words of a person, before it runs and while it does."""

import ast

import pytest
from pylabrobot.resources import cor_96_wellplate_360uL_Fb
from pylabrobot.resources.hamilton import hamilton_1_trough_60mL_Vb, hamilton_96_tiprack_300uL_filter

from src.exercise.sentences import round_of, sentence

NAMES = {"plate": cor_96_wellplate_360uL_Fb(name="plate"), "tips": hamilton_96_tiprack_300uL_filter(name="my_tips"), "buffer": hamilton_1_trough_60mL_Vb(name="buffer"),
         "column": 7, "VOLUME": 100, "COLUMNS": range(1, 13), "some": [2, 5, 9]}


def line(text):
    return ast.parse(f"async def f():\n {text}").body[0].body[0]


@pytest.mark.parametrize("text, before, now", (
    ("await star.setup()", "Start the robot", "Start the robot"),
    ('await star.pipettes.pick_up_tips(tips["A1:H1"])', "Take tips from tips", "Take 8 tips from my_tips A1 to H1"),
    ("await star.pipettes.aspirate([buffer] * 8, volumes=[VOLUME] * 8, lld_mode=star.LLDMode.CAPACITIVE)", "Draw liquid from buffer", "Draw 8 x 100 uL from buffer"),
    ('await star.pipettes.dispense(plate[f"A{column}:H{column}"], volumes=[VOLUME] * 8)', "Give liquid into plate", "Give 8 x 100 uL into plate A7 to H7"),
    ('await star.pipettes.dispense(plate["A1:B1"], volumes=[20, 40])', "Give liquid into plate", "Give 2 x 20 to 40 uL into plate A1 to B1"),
    ("await star.pipettes.dispense(find_wells(), volumes=[5])", "Give liquid into find_wells", "Give liquid into find_wells"),
    ("await star.pipettes.discard_tips()", "Throw the tips away", "Throw the tips away"),
    ("await star.iswap.park()", "", ""),
    ("x = await reader.read()", "", "")))
def test_a_line_in_words(text, before, now):
    assert (sentence(line(text)), sentence(line(text), NAMES)) == (before, now)


def test_nothing_of_the_script_is_run():
    called = []
    sentence(line("await star.pipettes.aspirate(wells(), volumes=[next(volumes)])"), {"wells": lambda: called.append(1), "volumes": iter([1])})
    assert not called


@pytest.mark.parametrize("over, now, says", (("COLUMNS", 7, "column 7 of 12"), ("range(1, 4)", 2, "column 2 of 3"), ("some", 5, "column 5, round 2 of 3"), ("zip(a, b)", 7, "column 7"),
                                             ("range(12)", 0, "column 0, round 1 of 12")))
def test_the_round_of_a_loop(over, now, says):
    assert round_of(line(f"for column in {over}:\n  pass"), {**NAMES, "column": now}) == says
    assert round_of(None, NAMES) == "" and round_of(line("for a, b in c:\n  pass"), NAMES) == ""
