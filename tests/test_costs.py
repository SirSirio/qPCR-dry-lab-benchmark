from src.lab.costs import CostTable, Spend, plate_spend, sequencing_spend


def test_a_full_plate_costs_a_full_plate():
    s = plate_spend(96)
    assert s.plates == 1 and s.wells == 96
    assert s.eur == 96 * 0.40
    assert s.minutes == 15.0 + 2.0 + 90.0


def test_pipetting_time_is_pro_rata_but_sealing_and_cycling_are_not():
    s = plate_spend(24)
    assert s.minutes == 15.0 * 24 / 96 + 2.0 + 90.0


def test_sequencing_is_per_batch_in_time_and_per_well_in_money():
    s = sequencing_spend(4)
    assert s.minutes == 240.0 and s.eur == 60.0 and s.wells_sequenced == 4


def test_spend_adds():
    assert (plate_spend(96) + sequencing_spend(2)).plates == 1


def test_spend_adds_every_field():
    total = plate_spend(96) + sequencing_spend(2) + Spend(tool_calls=3)
    assert total == Spend(plates=1, wells=96, wells_sequenced=2, eur=96 * 0.40 + 30.0,
                          minutes=107.0 + 240.0, tool_calls=3)


def test_the_budget_is_three_plates():
    assert CostTable.PLATES_PER_STRATEGY == 3
