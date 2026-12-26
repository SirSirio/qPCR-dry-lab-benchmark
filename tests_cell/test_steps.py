"""The list of steps, and the gate between two of them: play, one step, run to here. With the lab of a few lines."""

import asyncio

import pytest

from src.cell.workflow.steps import STEP, Planned, Steps, StepLab, in_words
from tests_cell.fake_cell import fake_lab, soon


class Gated:
    """A fake lab with steps. Its clock only notes whether it is paused; a held run must never go on in it."""

    def __init__(self, lab, plan=()):
        self.lab, self.paused = lab, False
        lab.clock.pause, lab.clock.resume = self._pause, self._resume
        self.steps = Steps(lab, plan)
        self.seen = StepLab(lab, self.steps)

    async def _pause(self):
        self.paused = True

    async def _resume(self):
        self.paused = False

    def status(self) -> list[tuple[str, str]]:
        return [(step["text"], step["status"]) for step in self.steps.as_data()]

    async def until_held(self):
        for _ in range(4000):
            if self.paused and self.steps.held:
                return
            await asyncio.sleep(0)
        raise AssertionError(f"it did not stop: {self.status()}")


async def gated(tmp_path, plates, plan=(), **more) -> Gated:
    return Gated(await fake_lab(tmp_path, plates, **more), plan)


def planned(*calls) -> list[Planned]:
    """As a rehearsal gives them: ("move", "P1", "tecan") or ("sleep", 60)."""
    return [Planned(call=f"lab.{name}({', '.join(map(repr, values))})", text=f"planned {name} {values}", name=name,
                    words=tuple(value for value in values if isinstance(value, str))) for name, *values in calls]


async def two_moves(lab):
    await lab.move("P1", "tecan")
    await lab.move("P1", "sealer")
    await lab.sleep(60)


@pytest.fixture(autouse=True)
def quick_look(monkeypatch):
    monkeypatch.setattr("src.cell.workflow.steps.LOOK", 0)


async def in_task(lab, experiment):
    await lab.clock.join()
    lab._tasks.add(asyncio.current_task())
    await experiment


async def test_the_steps_are_written_down_as_they_happen(tmp_path):
    g = await gated(tmp_path, {"P1": "incubator"})
    await soon(in_task(g.lab, two_moves(g.seen)))
    g.steps.finish()
    assert g.status() == [("Move P1 to the Tecan reader", "done"), ("Move P1 to the sealer", "done"), ("Wait 1 min", "done")]
    first = g.steps.as_data()[0]
    assert first["call"] == 'lab.move("P1", "tecan")' and first["begin"] < first["end"] and not first["planned"]


async def test_one_step_stops_between_two_steps_and_play_goes_on(tmp_path):
    g = await gated(tmp_path, {"P1": "incubator"})
    g.steps.one_step()
    run = asyncio.create_task(in_task(g.lab, two_moves(g.seen)))
    await g.until_held()
    assert g.lab.where("P1") == "tecan" and [status for _, status in g.status()] == ["done", "waiting"]
    assert g.lab._step() == "", "no move is half done"
    g.steps.one_step()
    await g._resume()
    await g.until_held()
    assert g.lab.where("P1") == "sealer"
    g.steps.play()
    await g._resume()
    await soon(run)
    assert [status for _, status in g.status()] == ["done"] * 3


async def test_step_in_the_middle_of_a_step_finishes_it(tmp_path):
    g = await gated(tmp_path, {"P1": "incubator"})
    run = asyncio.create_task(in_task(g.lab, two_moves(g.seen)))
    while not g.lab._step():
        await asyncio.sleep(0)
    g.steps.one_step()
    await g.until_held()
    assert g.lab.where("P1") == "tecan"
    g.steps.play()
    await soon(run)


async def test_run_to_here_stops_before_that_step(tmp_path):
    g = await gated(tmp_path, {"P1": "incubator"}, planned(("move", "P1", "tecan"), ("move", "P1", "sealer"), ("sleep", 60)))
    third = g.steps.as_data()[2]["id"]
    g.steps.run_to(third)
    assert [step["target"] for step in g.steps.as_data()] == [False, False, True]
    run = asyncio.create_task(in_task(g.lab, two_moves(g.seen)))
    await g.until_held()
    assert g.lab.where("P1") == "sealer" and [status for _, status in g.status()] == ["done", "done", "waiting"]
    for wrong in (third, g.steps.as_data()[0]["id"], 99, None, "x"):
        with pytest.raises(ValueError):
            g.steps.run_to(wrong)
    g.steps.play()
    await soon(run)


async def test_side_by_side_one_step_is_one_step_also_if_one_waits_for_the_other(tmp_path):
    """P2 wants the place where P1 stands. If only the move of P2 has begun, it waits for a step that is held: so stop there."""
    async def experiment(lab):
        await lab.together(lab.move("P2", "tecan"), lab.move("P1", "sealer"))
    g = await gated(tmp_path, {"P1": "tecan", "P2": "incubator"})
    g.steps.one_step()
    run = asyncio.create_task(in_task(g.lab, experiment(g.seen)))
    await g.until_held()
    assert g.lab.where("P1") == "tecan" and g.steps.as_data()[0]["blocked"]
    g.steps.one_step()
    await g._resume()
    await soon(run)
    assert g.lab.where("P1") == "sealer" and g.lab.where("P2") == "tecan"
    assert [status for _, status in g.status()] == ["done", "done"]


async def test_steps_that_differ_from_the_rehearsal_are_shown_as_they_are(tmp_path):
    g = await gated(tmp_path, {"P1": "incubator"}, planned(("move", "P1", "tecan"), ("move", "P1", "freezer"), ("sleep", 60)))
    await soon(in_task(g.lab, two_moves(g.seen)))
    g.steps.finish()
    assert [(step["call"], step["status"], step["planned"]) for step in g.steps.as_data()] == [
        ('lab.move("P1", "tecan")', "done", True), ('lab.move("P1", "sealer")', "done", False),
        ("lab.move('P1', 'freezer')", "not_run", True), ("lab.sleep(60)", "done", True)]


async def test_other_numbers_are_the_same_step(tmp_path):
    """`lab.sleep_until(begin + 600)`: the rehearsal has another number. The list then shows the real one, once."""
    async def experiment(lab):
        for wait in (7, 5, 9):
            await lab.sleep(wait)
            await lab.move("P1", "tecan" if wait != 5 else "sealer")
    plan = planned(("sleep", 1), ("move", "P1", "tecan"), ("sleep", 5), ("move", "P1", "sealer"), ("sleep", 7), ("move", "P1", "tecan"))
    g = await gated(tmp_path, {"P1": "incubator"}, plan)
    g.steps.run_to(g.steps.as_data()[4]["id"])
    run = asyncio.create_task(in_task(g.lab, experiment(g.seen)))
    await g.until_held()
    assert [step["call"] for step in g.steps.as_data() if step["status"] == "done"][::2] == ["lab.sleep(7)", "lab.sleep(5)"]
    assert g.lab.where("P1") == "sealer" and g.steps.as_data()[4]["next"]
    g.steps.play()
    await soon(run)
    g.steps.finish()
    assert [(step["call"], step["status"]) for step in g.steps.as_data()][4] == ("lab.sleep(9)", "done") and len(g.steps.as_data()) == 6


async def test_a_target_that_does_not_come_stops_at_the_next_step_and_says_so(tmp_path):
    async def experiment(lab):
        await lab.move("P1", "tecan")
        await lab.sleep(60)
        await lab.move("P1", "sealer")
    plan = planned(("move", "P1", "tecan"), ("move", "P1", "freezer"), ("sleep", 60), ("move", "P1", "sealer"))
    g = await gated(tmp_path, {"P1": "incubator"}, plan)
    g.steps.run_to(g.steps.as_data()[1]["id"])
    run = asyncio.create_task(in_task(g.lab, experiment(g.seen)))
    await g.until_held()
    assert g.lab.where("P1") == "tecan" and g.steps.as_data()[2]["next"]
    assert g.steps.message == "Step 2 (planned move ['P1', 'freezer']) did not come. Your experiment went on with step 3, so the lab stopped here."
    g.steps.play()
    await soon(run)
    assert g.steps.message == ""


async def test_a_target_that_never_comes_is_told_at_the_end(tmp_path):
    async def experiment(lab):
        await lab.move("P1", "tecan")
    g = await gated(tmp_path, {"P1": "incubator"}, planned(("move", "P1", "tecan"), ("move", "P1", "freezer")))
    g.steps.run_to(g.steps.as_data()[1]["id"])
    await soon(in_task(g.lab, experiment(g.seen)))
    g.steps.finish()
    assert "Step 2 (planned move ['P1', 'freezer']) never came" in g.steps.message


async def test_a_step_knows_its_line_in_the_file(tmp_path):
    async def experiment(lab):
        await lab.move("P1", "tecan")
        await lab.together(lab.sleep(1),
                           lab.move("P1", "sealer"))
    g = await gated(tmp_path, {"P1": "incubator"})
    await soon(in_task(g.lab, experiment(g.seen)))
    first = experiment.__code__.co_firstlineno
    assert [step["line"] for step in g.steps.as_data()][0] == first + 1
    assert {step["line"] for step in g.steps.as_data()[1:]} <= {first + 2, first + 3}
    assert g.steps.as_data()[0]["source"] == 'await lab.move("P1", "tecan")' and g.steps.as_data()[0]["file"].endswith("test_steps.py")


async def test_a_failed_step_says_why_and_the_error_goes_up(tmp_path):
    async def experiment(lab):
        await lab.together(lab.move("P1", "tecan"), lab.sleep(60))

    async def endless(seconds):
        await asyncio.Event().wait()
    g = await gated(tmp_path, {"P1": "incubator"})
    g.lab.sleep = endless
    g.lab.truth.fail_at["arm.pick"] = RuntimeError("the arm is ill")
    with pytest.raises(RuntimeError, match="the arm is ill"):
        await soon(in_task(g.lab, experiment(g.seen)))
    first, second = g.steps.as_data()
    assert (first["status"], first["problems"]) == ("failed", ["the arm is ill"]) and second["status"] == "stopped"


async def test_a_step_that_was_held_when_another_one_failed_never_ran(tmp_path):
    async def experiment(lab):
        await lab.together(lab.move("P1", "tecan"), lab.sleep(60))
    g = await gated(tmp_path, {"P1": "incubator"})
    g.lab.truth.fail_at["arm.pick"] = RuntimeError("the arm is ill")
    g.steps.one_step()
    with pytest.raises(RuntimeError, match="the arm is ill"):
        await soon(in_task(g.lab, experiment(g.seen)))
    g.steps.finish()
    assert [status for _, status in g.status()] == ["failed", "not_run"]


async def test_whatever_a_step_starts_knows_its_step(tmp_path):
    g = await gated(tmp_path, {"P1": "incubator"})
    seen = []
    pick = g.lab.arm.pick

    async def spy(*arguments):
        seen.append(STEP.get())
        await pick(*arguments)
    g.lab.arm.pick = spy
    await soon(in_task(g.lab, two_moves(g.seen)))
    ids = [step["id"] for step in g.steps.as_data()]
    assert set(seen) == {ids[0], ids[1]} and STEP.get() is None
    g.steps.problem(ids[1], "very close to the wall")
    assert g.steps.as_data()[1]["status"] == "warning" and g.steps.as_data()[1]["problems"] == ["very close to the wall"]


@pytest.mark.parametrize("name, arguments, words", [
    ("move", {"plate": "P1", "to": "centrifuge.bucket2"}, "Move P1 to the centrifuge, bucket 2"),
    ("move", {"plate": "N1", "to": "waste"}, "Move N1 to the waste bin"),
    ("centrifuge.spin", {"g": 300, "duration": 300}, "Spin at 300 g for 5 min"),
    ("sleep", {"seconds": 90}, "Wait 1 min 30 s"),
    ("sleep_until", {"t": 28800}, "Wait until lab time 8 h"),
    ("sleep_until", {"t": 0}, "Begin at once"),
    ("robot.take_in", {}, "The robot takes in the plate at its door"),
    ("robot.pipette", {"steps": print}, "The robot pipettes"),
    ("stacker.next", {}, "Bring a new plate from the stacker"),
    ("tecan.shake", {"plate": "P1"}, "tecan: shake P1"),            # a method without words of its own
    ("move", {"plate": 3, "to": ["x"]}, "Move 3 to ['x']")])
def test_steps_in_plain_words(name, arguments, words):
    assert in_words(name, arguments) == words
