"""The whole command in room G: one pair of plates, one round to the centrifuge and back."""

from tests_cell.run_bench import command, one_round, write  # noqa: F401


def test_one_round(command, write):
    one_round(command, write, "g")
