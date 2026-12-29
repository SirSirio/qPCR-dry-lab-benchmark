"""What goes wrong in a run is told once for each cause and in plain words. The lines of both versions of PyLabRobot are known: the installed one, and our repaired one."""

import logging

import pytest

from src.exercise.said import Said
from src.exercise.story import Story
from src.plr_models.hamilton_star.collisions import StarFinding

OURS = "channel {} draws 100.0 uL from buffer, which holds 400.0 uL: by that count it reaches about 50.0 uL, the rest is air"
STAYS = "about {} uL stay in buffer; with less than about 1000 uL some tips may draw air (advice from practice, not a measured limit)"
CAPPED = "the tip in buffer is capped at 165.08 mm: immersion depth 2.00 -> 1.72 mm, surface following 0.0 -> 0.0 mm"
SHORT = [OURS.format(k) for k in range(8)] + [STAYS.format(0)]
TOO_LITTLE = [f"channel {k} dispenses 100.0 uL into plate_well_{row}3 from a tip holding 50.0 uL; the rest is air" for k, row in enumerate("ABCDEFGH")]


def finding(thing, does, level="error", part="the tips of channels 0 to 7", way="on the way down"):
    return StarFinding(kind="collision" if level == "error" else "touches", part=part, thing=thing, at=(1, 2, 3), depth=1.0, gap=0.0, when=1.0, stop=1.0, boxes=(), level=level,
                       step="Step 2", text=f"{way} {part} would {does}, at x 314, y 151, height 165 mm on the deck")


FLOOR = finding("the floor of buffer", "touch, with 0.0 mm of room, the floor of buffer", "warning")
WALL = finding("the wall of buffer", "go 1.3 mm through the wall of buffer", part="the tip of channel 7")


@pytest.fixture
def story():
    return Story()


def test_what_pylabrobot_logs_is_kept_until_somebody_asks():
    handler, log = Said(), logging.getLogger("pylabrobot.test_of_the_words")
    log.addHandler(handler)
    log.propagate = False
    log.warning("%d tips", 8), log.info("not worth a word")
    assert handler.take() == ["8 tips"] and handler.take() == []
    log.removeHandler(handler)


def test_a_trough_that_runs_dry_is_one_story_that_grows(story):
    """The exercise with 2 mL: too little for the tips, their ends on the floor, too little in the wells, and one round later the end."""
    [first] = story.hear(3, SHORT, [WALL, FLOOR])
    assert first.title == "The liquid in buffer runs out" and first.level == "error" and first.step == 3
    assert first.text == ("8 tips want 100 uL each, but only 400 uL are there: each gets about 50 uL, and air for the rest. "
                          "The tips go down to its floor and press on it, and the tip of channel 7 also hits its wall.")
    assert first.finding is WALL and first.help == "Put more liquid into buffer before the start, or draw less."
    [second] = story.hear(4, TOO_LITTLE)
    assert second.key == first.key and second.text == first.text + " 8 wells get 50 uL and not 100 uL: plate A3 to H3." and second.step == 3
    assert story.hear(3, [], [WALL, FLOOR]) == [], "nothing new"
    [third] = story.stop(3, "channel 0 found no liquid in buffer", 47)
    assert third.text == second.text + " Nothing is left in the next round: channel 0 finds no liquid, and the script ends at line 47."
    assert story.told == [third]


def test_a_trough_that_was_never_filled(story):
    story.hear(1, [], [FLOOR])
    [only] = story.stop(1, "channel 0 found no liquid in buffer", 40)
    assert story.told == [only] and only.text == "The tips go down to its floor and press on it. Nothing is left in it: channel 0 finds no liquid, and the script ends at line 40."


def test_the_installed_version_gives_to_the_first_channels_only(story):
    [one] = story.hear(3, [f"channel {channel} draws 100.0 uL from buffer, which holds {held:.1f} uL; the rest is air" for channel, held in ((4, 20), (5, 0), (6, 0), (7, 0))])
    assert one.text == "Channel 4 gets 20 uL and not 100 uL, channels 5 to 7 get nothing, only air." and one.level == "warning"


def test_a_trough_that_stays_empty_for_many_columns_does_not_make_a_long_list(story):
    """Without a search for the liquid the robot goes on to the end, and gives air."""
    for column in range(6, 13):
        story.hear(3, [f"channel {k} draws 50.0 uL from buffer, which holds 0.0 uL; the rest is air" for k in range(8)])
        story.hear(4, [f"channel {k} dispenses 50.0 uL into plate_well_{row}{column} from a tip holding 0.0 uL; the rest is air" for k, row in enumerate("ABCDEFGH")])
    assert [one.text for one in story.told] == ["Channels 0 to 7 get nothing, only air. 56 wells get 0 uL and not 50 uL: plate columns 6 to 12."]
    assert story.of_step(4) == story.of_step(3) == story.told


def test_eight_wells_that_run_short_are_one_place(story):
    """03_loop.py: column 1 is drawn from again and again."""
    def draw(there, each):
        return story.hear(2, [f"channel {k} draws 50.0 uL from plate_well_{row}1, which holds {there} uL: by that count it reaches about {each} uL, the rest is air" for k, row in enumerate("ABCDEFGH")])
    draw("50.0", "17.9")
    [one] = draw("32.1", "0.0")
    assert story.told == [one] and one.title == "The tips do not reach enough liquid in plate A1 to H1" and "liquid_heights" in one.help
    assert one.text == ("8 tips want 50 uL each. There are 50 uL in each well, but the tips reach only about 17.9 uL of it, and draw air for the rest. After that they get only air.")
    [end] = story.stop(2, "channel 3 found no liquid in plate_well_D1", 40)
    assert end.key == one.key


def test_a_note_comes_once_for_all_columns(story):
    for column in (2, 3, 4):
        assert story.hear(3, [f"the tip in plate_well_{row}{column} is capped at 186.65 mm: immersion depth 2.00 -> 1.00 mm, surface following 0.0 -> 0.0 mm" for row in "ABCDEFGH"]) == []
    assert story.notes() == ["The tips stop at the floor of plate A2 to H2: they are 1.00 mm deep in the liquid, not 2.00 mm."]


def test_wells_that_get_too_little_without_a_known_reason(story):
    names = ("A1", "C1", "D1")
    told = story.hear(4, [f"channel {k} dispenses 100.0 uL into plate_well_{well} from a tip holding 0.0 uL; the rest is air" for k, well in enumerate(names)])
    assert [one.text for one in told] == ["3 wells get 0 uL and not 100 uL: plate A1, C1, D1."]


def test_what_is_still_enough_is_only_a_note(story):
    """The exercise with 10 mL ends with 400 uL in the trough. That is right, and no reason for a warning."""
    assert story.hear(3, [STAYS.format(400)] + [CAPPED] * 8) == [] and story.told == []
    assert story.notes() == ["About 400 uL stay in buffer. With less than about 1000 uL some tips may draw air (advice from practice, not a measured limit).",
                             "The tips stop at the floor of buffer: they are 1.72 mm deep in the liquid, not 2.00 mm."]
    assert story.notes() == []


def test_a_plate_that_stands_too_high_is_one_entry_for_all_columns(story):
    for column in range(1, 13):
        [one] = story.hear(4, [], [finding(f"the floor of plate A{column} to H{column}", f"go 9.0 mm through the floor of plate A{column} to H{column}")])
    assert story.told == [one] and (one.title, one.level, one.step) == ("Collision with the floor", "error", 4)
    assert one.text == "The tips of channels 0 to 7 would go 9.0 mm through the floor of plate A1 to H1, on the way down. The same 11 times more, the last at A12 to H12."
    assert one.finding.thing == "the floor of plate A1 to H1" and one.small.startswith("x 314") and "liquid_heights" in one.help


def test_warnings_and_errors_and_what_to_do(story):
    story.hear(4, [], [finding("the floor of plate A1 to H1", "touch, with 0.0 mm of room, the floor of plate A1 to H1", "warning")])
    story.hear(5, [], [finding("plate", "hit plate: 4.0 mm too low", way="on the way across"), finding("buffer", "miss buffer: beside it by 13.0 mm")])
    touch, across, miss = story.told
    assert touch.level == "warning" and touch.text == "The tips of channels 0 to 7 would touch the floor of plate A1 to H1, on the way down."
    assert across.level == "error" and "minimum_traverse_height_start" in across.help
    assert miss.title == "They would miss it" and "track" in miss.help


def test_a_line_and_an_error_that_we_do_not_know_come_as_they_are_and_once(story):
    story.hear(2, ["something new", "something new"])
    story.stop(2, "ValueError: no such well", 31)
    assert [(one.title, one.text, one.level) for one in story.told] == [("Look at this", "Something new.", "warning"), ("The script has ended at line 31", "ValueError: no such well.", "error")]
