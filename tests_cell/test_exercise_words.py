"""What PyLabRobot writes into its log becomes some plain sentences on the page. The sentences of both versions are known: the installed one, and our repaired one."""

import logging

import pytest

from src.exercise.said import Said, plain

OURS = "channel {} draws 100.0 uL from buffer, which holds 420.0 uL: by that count it reaches about 52.5 uL, the rest is air"
STAYS = "about {} uL stay in buffer; with less than about 1000 uL some tips may draw air (advice from practice, not a measured limit)"
CAPPED = "the tip in buffer is capped at 165.08 mm: immersion depth 2.00 -> 1.72 mm, surface following 0.0 -> 0.0 mm"


@pytest.fixture
def said():
    handler, log = Said(), logging.getLogger("pylabrobot.test_of_the_words")
    log.addHandler(handler)
    log.propagate = False
    yield handler, log
    log.removeHandler(handler)


def test_eight_warnings_of_a_trough_that_runs_short_are_one_sentence(said):
    handler, log = said
    for channel in range(8):
        log.warning(OURS.format(channel))
    log.warning(STAYS.format(0))
    warnings, notes = handler.take()
    assert warnings == ["Not enough liquid in buffer: 8 tips want 100 uL each, but only 420 uL are there. Each gets about 52.5 uL and draws air for the rest.",
                        "Now buffer is empty."]
    assert notes == [] and handler.take() == ([], []), "each is said once"


def test_the_installed_version_gives_to_the_first_channels_only(said):
    handler, log = said
    for channel, held in ((4, 20.0), (5, 0.0), (6, 0.0), (7, 0.0)):
        log.warning("channel %d draws %.1f uL from %s, which holds %.1f uL; the rest is air", channel, 100.0, "buffer", held)
    assert handler.take()[0] == ["Not enough liquid in buffer: channel 4 gets 20 uL and not 100 uL, channels 5 to 7 get nothing. They draw air for the rest."]


def test_wells_that_get_too_little(said):
    handler, log = said
    for channel, row in enumerate("ABCDEFGH"):
        log.warning("channel %d dispenses %.1f uL into %s from a tip holding %.1f uL; the rest is air", channel, 100.0, f"plate_well_{row}3", 52.5)
    log.warning("channel 0 dispenses 100.0 uL into plate_well_A4 from a tip holding 20.0 uL; the rest is air")
    assert handler.take()[0] == ["8 wells get 52.5 uL and not 100 uL, because the tips hold no more: plate A3 to H3.",
                                 "1 well gets 20 uL and not 100 uL, because the tip holds no more: plate A4."]


def test_wells_that_are_no_row_are_all_named(said):
    handler, log = said
    for channel, well in enumerate(("A1", "C1", "D1")):
        log.warning(f"channel {channel} dispenses 100.0 uL into plate_well_{well} from a tip holding 0.0 uL; the rest is air")
    assert handler.take()[0] == ["3 wells get 0 uL and not 100 uL, because the tips hold no more: plate A1, C1, D1."]


def test_little_is_left_but_not_nothing(said):
    handler, log = said
    log.warning(STAYS.format(900))
    assert handler.take()[0] == ["About 900 uL stay in buffer. With less than about 1000 uL some tips may draw air (advice from practice, not a measured limit)."]


def test_what_the_robot_does_by_itself_is_only_a_note(said):
    handler, log = said
    for _ in range(8):
        log.warning(CAPPED)
    log.info("not worth a word")
    warnings, notes = handler.take()
    assert warnings == [] and notes == ["The tips stop at the floor of buffer: they are 1.72 mm deep in the liquid, not 2.00 mm."]


def test_a_sentence_that_we_do_not_know_comes_as_it_is_and_once(said):
    handler, log = said
    log.warning("something new"), log.warning("something new")
    assert handler.take()[0] == ["something new"]


def test_the_error_of_an_empty_trough():
    assert plain("channel 0 found no liquid in buffer") == "There is no liquid left in buffer: channel 0 searched for it down to the floor."
    assert plain("another error") == "another error"
