"""When a machine fails: what the program still knows, what is blocked, and how the others stop. With fakes."""

import asyncio

import pytest

from src.cell.control.arm import EmptyGrip, NotReady
from src.cell.control.incubator import ErrorNotCleared
from src.cell.control.places import Blocked, PlaceError
from tests_cell.fake_cell import fake_lab, kinds, soon

BROKEN = "the cable is broken"


@pytest.mark.parametrize("moment, plate_is, blocked", [
    ("incubator.fetch", "uncertain: incubator.slot1 or incubator", "incubator"),
    ("centrifuge.present", "incubator.slot1", None),
    ("arm.pick", "uncertain: incubator or arm", "incubator"),
    ("arm.pick, going out", "arm", None),
    ("arm.place", "uncertain: arm or turn.middle", "turn.middle"),
    ("arm.place, going out", "turn.middle", None),
])
async def test_two_possible_places_if_the_act_was_not_confirmed(tmp_path, moment, plate_is, blocked):
    lab = await fake_lab(tmp_path, {"P1": "incubator", "P2": "sealer", "P3": "cold"})
    lab.truth.fail_at[moment] = ConnectionError(BROKEN)
    with pytest.raises(ConnectionError, match=BROKEN):
        await soon(lab.move("P1", "centrifuge.bucket1"))
    assert lab.where("P1") == plate_is
    state = await lab.state()
    assert state["plates"]["P1"]["certain"] == ("uncertain" not in plate_is)
    assert len(state["alarms"]) == 1 and BROKEN in state["alarms"][0] and "P1" in state["alarms"][0]
    assert lab.lines[-1]["kind"] == "error" and lab.lines[-1]["error"] == BROKEN
    if "uncertain" in plate_is:
        with pytest.raises(PlaceError, match="P1 cannot go to rescue: it is not certain where it is"):
            await soon(lab.move("P1", "rescue"))
    if blocked and "arm" not in plate_is:
        with pytest.raises(PlaceError, match=f"P3 cannot go to {blocked}: {blocked} is blocked, P1 may be there"):
            await soon(lab.move("P3", blocked))
    if moment.startswith("arm"):
        for act in (lambda: lab.move("P2", "tecan"), lambda: lab.centrifuge.spin(300, 60)):
            with pytest.raises(Blocked, match=BROKEN):
                await soon(act())
    elif blocked is None:
        await soon(lab.move("P1", "tecan"))         # the arm had nothing to do with it


async def test_storing_fails(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "tecan"})
    lab.truth.fail_at["incubator.store"] = RuntimeError(BROKEN)
    with pytest.raises(RuntimeError):
        await soon(lab.move("P1", "incubator"))
    assert lab.where("P1") == "uncertain: incubator or incubator.slot1"


async def test_the_jaws_close_on_nothing(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "tecan", "P2": "sealer"})
    lab.truth.place["P1"] = "floor"
    with pytest.raises(EmptyGrip):
        await soon(lab.move("P1", "capper"))
    assert lab.where("P1") == "uncertain: tecan or lost"
    await soon(lab.move("P2", "capper"))            # the arm is folded and goes on


async def test_a_plate_lost_on_the_way(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "tecan"})
    lab.truth.fail_at["arm.place"] = EmptyGrip("P1", "capper", "lost on the way to capper")
    with pytest.raises(EmptyGrip):
        await soon(lab.move("P1", "capper"))
    assert lab.where("P1") == "uncertain: capper or lost"


async def test_an_arm_that_did_not_begin(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "tecan"})
    lab.truth.fail_at["arm.pick"] = NotReady("not folded")
    with pytest.raises(NotReady):
        await soon(lab.move("P1", "capper"))
    assert lab.where("P1") == "tecan"


async def test_an_incubator_that_did_not_begin(tmp_path):
    """An old error still stands in it. It was sent nothing, so the plate has not moved and is where it was."""
    lab = await fake_lab(tmp_path, {"P1": "incubator"})
    lab.truth.fail_at["incubator.fetch"] = ErrorNotCleared("02: MTP not loaded on handler shovel")
    with pytest.raises(ErrorNotCleared):
        await soon(lab.move("P1", "tecan"))
    assert lab.where("P1") == "incubator.slot1"


async def test_no_spin_with_an_uncertain_plate(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "tecan", "P2": "sealer"})
    lab.truth.fail_at["arm.place"] = EmptyGrip("P1", "centrifuge.bucket1", "lost")

    async def spin_soon():
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        with pytest.raises(PlaceError, match="cannot spin: P1 may be there"):
            await lab.centrifuge.spin(300, 60)
        return "refused"

    async def move():
        with pytest.raises(EmptyGrip):
            await lab.move("P1", "centrifuge.bucket1")
    assert await soon(lab.together(move(), spin_soon())) == [None, "refused"]
    assert "centrifuge.spin" not in lab.truth.calls


async def test_a_spin_that_fails(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "centrifuge.bucket1"})
    lab.truth.fail_at["centrifuge.spin"] = RuntimeError(BROKEN)
    with pytest.raises(RuntimeError):
        await soon(lab.centrifuge.spin(300, 60))
    assert [line["kind"] for line in lab.lines[-2:]] == ["spin", "error"] and lab.alarms == [f"Centrifuge: {BROKEN}"]
    assert lab.where("P1") == "centrifuge.bucket1"


# ---- the others stop

@pytest.mark.parametrize("seed", range(12))
async def test_a_running_move_is_finished_and_a_waiting_one_does_not_begin(tmp_path, seed):
    lab = await fake_lab(tmp_path, {"P1": "incubator", "P2": "sealer", "P3": "stacker"}, seed=seed)

    async def fails():
        for _ in range(seed * 3):
            await asyncio.sleep(0)
        raise KeyError("a mistake in the experiment")
    with pytest.raises(KeyError, match="a mistake"):
        await soon(lab.together(lab.move("P1", "centrifuge.bucket1"), lab.move("P2", "tecan"),
                                lab.move("P3", "tecan"), fails()))
    assert lab.where("P1") in ("incubator.slot1", "centrifuge.bucket1")
    assert lab.where("P2") in ("sealer", "tecan") and lab.where("P3") == "stacker"
    assert lab.truth.place == {plate: lab.where(plate) for plate in ("P1", "P2", "P3")}
    assert lab.locks._holders == {} and lab.locks.running == 1 and lab.alarms == []
    await soon(lab.move("P3", "rescue"))


async def test_a_running_spin_is_finished(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "centrifuge.bucket1"})

    async def fails():
        while "centrifuge.spin" not in lab.truth.calls:
            await asyncio.sleep(0)
        raise KeyError("a mistake")
    with pytest.raises(KeyError):
        await soon(lab.together(lab.centrifuge.spin(300, 60), fails()))
    assert lab.lines[-1]["kind"] == "spun"


async def test_the_cause_goes_up_even_if_its_consequence_was_faster(tmp_path):
    lab = await fake_lab(tmp_path, {"P1": "tecan"})

    async def breaks():
        for _ in range(20):
            await asyncio.sleep(0)
        raise ConnectionError(BROKEN)

    async def is_blocked():
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        raise Blocked("because of the other one")
    with pytest.raises(ConnectionError, match=BROKEN):
        await soon(lab.together(lab.to_the_end(breaks()), is_blocked()))
    with pytest.raises(Blocked):
        await soon(lab.together(is_blocked()))


@pytest.mark.parametrize("moment", ["arm.pick", "arm.place", "arm.place, going out", "incubator.fetch", "centrifuge.present"])
@pytest.mark.parametrize("seed", range(4))
async def test_after_an_error_the_run_ends_with_the_first_error(tmp_path, moment, seed):
    lab = await fake_lab(tmp_path, {f"P{k}": "incubator" for k in range(1, 5)}, seed=seed)
    lab.truth.fail_at[moment] = ConnectionError(BROKEN)

    async def rounds(plate, place):
        for _ in range(3):
            await lab.move(plate, place)
            await lab.move(plate, "incubator")
    with pytest.raises(ConnectionError, match=BROKEN):
        await soon(lab.together(rounds("P1", "centrifuge.bucket1"), rounds("P2", "tecan"),
                                rounds("P3", "sealer"), rounds("P4", "centrifuge.bucket1")))
    for plate, there in lab.truth.place.items():
        assert there in lab._plates.places(plate)


async def test_a_machine_that_was_stopped_in_the_middle(tmp_path):
    """What the stand-ins do after a failed call."""
    lab = await fake_lab(tmp_path, {"P1": "tecan", "P2": "sealer"})
    lab.uncertain("P1", "tecan", "tecan.inside", TimeoutError("no answer"))
    assert lab.where("P1") == "uncertain: tecan or tecan.inside"
    assert lab.alarms == ["P1 (uncertain: tecan or tecan.inside): no answer"]
    with pytest.raises(PlaceError, match="tecan is blocked, P1 may be there"):
        await soon(lab.move("P2", "tecan"))
    lab.record("P1", "tecan", by="a person")
    assert kinds(lab)[-1] == ("placed", "tecan")
