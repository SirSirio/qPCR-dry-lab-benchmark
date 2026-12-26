"""The table at the end of a run."""

from src.cell.workflow.run import table


def lines(minutes: float) -> list[dict]:
    """P1 left the incubator and came back after so many minutes."""
    back = 100 + 60 * minutes
    return [{"n": 1, "t": 0, "kind": "appeared", "plate": "P1", "at": "incubator.slot1"},
            {"n": 2, "t": 100, "kind": "placed", "plate": "P1", "at": "incubator"},
            {"n": 3, "t": back, "kind": "placed", "plate": "P1", "at": "incubator.slot1"}]


def test_a_plate_that_was_outside_too_long_is_marked():
    assert "64.3 min, over 30" in table(lines(64.3), 9999)


def test_a_plate_in_time_has_no_mark():
    assert "9.3 min" in table(lines(9.3), 9999) and "over" not in table(lines(9.3), 9999)
