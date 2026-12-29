"""The memory of the tips, from run to run."""

import json
import os

import pytest

from src.ot2.gels.tips import ROWS, SINGLE_TIPS, STRIP_TIPS, NextTips, NoTips, Tips


def column(number, rows=ROWS):
    return [f"{row}{number}" for row in rows]


def test_a_new_memory_has_all_tips(tmp_path):
    tips = Tips.load(tmp_path / "not" / "there.json")
    assert tips.gone(10) == tips.gone(11) == [] and tips.is_there(10, "A1")


def test_what_is_used_is_known_to_the_next_program_at_once(tmp_path):
    file = tmp_path / "runs" / "tips.json"
    Tips.load(file).used(10, "B1", "A1", "A10", "A2")
    assert Tips.load(file).gone(10) == ["A1", "A2", "A10", "B1"]
    assert json.loads(file.read_text()) == {"10": ["A1", "A2", "A10", "B1"], "11": []}
    assert [path.name for path in file.parent.iterdir()] == ["tips.json"]


def test_a_new_rack_empties_the_memory_of_that_rack_only(tmp_path):
    file = tmp_path / "tips.json"
    tips = Tips.load(file)
    tips.used(10, "A1")
    tips.used(11, "H12")
    tips.new_rack(10)
    assert (Tips.load(file).gone(10), Tips.load(file).gone(11)) == ([], ["H12"])


def test_two_programs_do_not_forget_what_the_other_has_written(tmp_path):
    """The page is open while a run goes on."""
    page, run = Tips.load(tmp_path / "tips.json"), Tips.load(tmp_path / "tips.json")
    run.used(10, "A1")
    page.used(11, "H12")
    assert page.gone(10) == ["A1"]


def test_a_copy_does_not_write(tmp_path):
    tips = Tips.load(tmp_path / "tips.json")
    tips.copy().used(10, "A1")
    assert tips.gone(10) == [] and not (tmp_path / "tips.json").exists()


def test_a_file_that_somebody_reads_just_now_is_written_a_moment_later(tmp_path, monkeypatch):
    """Windows refuses to replace a file that another program has open. That must not end a run at a pick up."""
    plain, refused = os.replace, []

    def replace(new, old):
        if len(refused) < 3:
            refused.append(old)
            raise PermissionError("in use")
        plain(new, old)
    monkeypatch.setattr(os, "replace", replace)
    Tips.load(tmp_path / "tips.json").used(10, "A1")
    assert len(refused) == 3 and Tips.load(tmp_path / "tips.json").gone(10) == ["A1"]


def test_a_run_goes_on_when_the_file_stays_locked_and_writes_it_later(tmp_path, monkeypatch):
    monkeypatch.setattr("src.ot2.gels.tips.PATIENCE", 0.05)
    file, plain = tmp_path / "tips.json", os.replace
    tips = Tips.load(file)
    tips.used(10, "A1")

    def replace(new, old):
        raise PermissionError("in use")
    monkeypatch.setattr(os, "replace", replace)
    tips.used(10, "B1")
    tips.used(11, "H12")
    assert tips.gone(10) == ["A1", "B1"] and Tips.load(file).gone(10) == ["A1"]
    assert "slot 10: B1; slot 11: H12" in tips.write_late()
    with pytest.raises(PermissionError):                    # the page must know that its new rack was not written down
        tips.new_rack(10)
    monkeypatch.setattr(os, "replace", plain)
    assert tips.write_late() == "" and Tips.load(file).gone(10) == ["A1", "B1"] and Tips.load(file).gone(11) == ["H12"]


def test_a_tip_that_another_run_has_used_is_not_used_again(tmp_path):
    first, second = Tips.load(tmp_path / "tips.json"), Tips.load(tmp_path / "tips.json")
    first.used(10, "A1", "B1")
    with pytest.raises(ValueError, match="A1, B1 in slot 10 were used already"):
        second.used(10, "A1", "B1", "C1")
    assert Tips.load(tmp_path / "tips.json").gone(10) == ["A1", "B1"]


@pytest.mark.parametrize("text", ["", "{}", '{"10": ["Z1"], "11": []}', '{"10": ["A13"], "11": []}', '{"10": ["A01"], "11": []}', '{"10": 5, "11": []}'])
def test_a_broken_file_is_said_and_not_taken_for_full_racks(tmp_path, text):
    (tmp_path / "tips.json").write_text(text)
    with pytest.raises(ValueError, match="cannot be read"):
        Tips.load(tmp_path / "tips.json")


def test_a_tip_that_does_not_exist():
    with pytest.raises(ValueError, match="no tip 'I1'"):
        Tips().used(10, "I1")


# ---- the next free ones

def for_loads(gone, *kinds):
    return NextTips(Tips({10: gone})).for_loads(list(kinds))


def test_strips_take_the_next_complete_column():
    tips = Tips({10: set(column(1) + ["C2"] + column(4))})
    assert NextTips(tips).for_loads(["strip"] * 3) == [column(3), column(5), column(6)]
    assert tips.gone(10) == sorted(column(1) + ["C2"] + column(4), key=lambda name: (name[0], int(name[1:])))       # nothing is taken yet


def test_half_strips_share_a_column_the_front_half_first():
    """The empty nozzles hang in front: the back half can only be taken when nothing stands in front of it any more."""
    assert for_loads(set(), "half", "half", "half") == [column(1, "EFGH"), column(1, "ABCD"), column(2, "EFGH")]


def test_half_columns_that_a_stopped_run_left_are_taken_first():
    gone = set(column(1) + column(2, "EFGH") + column(3, "ABCD"))
    assert for_loads(gone, "half", "half", "half") == [column(2, "ABCD"), column(3, "EFGH"), column(4, "EFGH")]


def test_a_half_whose_back_tip_comes_alone_has_nothing_behind_it():
    """The 4th nozzle takes that tip, so three nozzles reach over the spots behind it. The other halves make room for that, and no column more is used."""
    assert for_loads(set(), "half", "half", "half and one", "half") == [column(1, "EFGH"), column(2, "EFGH"), column(1, "ABCD"), column(2, "ABCD")]
    assert for_loads(set(), "half", "half and one") == [column(1, "EFGH"), column(1, "ABCD")]
    assert for_loads(set(column(1, "EFGH")), "half", "half and one") == [column(2, "EFGH"), column(1, "ABCD")]
    assert for_loads(set(column(1, "ABCD")), "half", "half and one") == [column(2, "EFGH"), column(1, "EFGH")], "a front half with nothing behind it"


def test_what_a_run_leaves_that_was_stopped_before_its_ladder():
    """7 tips are gone, or 3, and the one for the ladder stands there alone. Later runs leave it and are not disturbed by it."""
    for alone in (set(column(1, "BCDEFGH")), set(column(1, "EFGH") + column(1, "BCD")), set(column(1, "ABCD") + column(1, "FGH"))):
        assert Tips({10: alone}).columns_left(4) == 11
        assert for_loads(alone, "strip", "half", "half and one") == [column(2), column(3, "EFGH"), column(3, "ABCD")]


def test_a_back_half_with_something_in_front_of_it_is_never_taken():
    with pytest.raises(NoTips) as stop:
        for_loads({name for number in range(2, 13) for name in column(number)} | {"E1"}, "half")
    assert stop.value.slot == STRIP_TIPS


def test_single_tips_from_the_front_to_the_back_and_from_the_right():
    following = NextTips(Tips({11: set(column(12))}))
    assert [following.single()[0] for _ in range(9)] == ["H11", "G11", "F11", "E11", "D11", "C11", "B11", "A11", "H10"]


def test_a_single_tip_with_another_one_in_front_is_not_taken():
    """G12 went first, whyever: H12 is the next one, and only then F12."""
    following = NextTips(Tips({11: {"G12"}}))
    assert [following.single()[0] for _ in range(2)] == ["H12", "F12"]


def test_no_single_tip_left():
    with pytest.raises(NoTips) as stop:
        NextTips(Tips({11: {name for number in range(1, 13) for name in column(number)}})).single()
    assert stop.value.slot == SINGLE_TIPS
