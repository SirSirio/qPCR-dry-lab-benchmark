"""How long the arm and the channels of the STARlet take, and where they are on the way. No viewer, no clock, no internet.

The times of single ways stand in a table of PyLabRobot's pull request 1470; its logs themselves are not public. The numbers of motion.py were
fitted to the same logs, so this shows that the arithmetic is right, and not that another robot is as fast. The waiting times were read in two videos
of real robots that PyLabRobot drives; they stand here a second time, written by hand.
"""

import math

import pytest
from pylabrobot.hamilton.star import STARlet

from src.plr_models.hamilton_star.motion import NUMBERS, PYLABROBOT, VENUS, Ride, Stay, aspirate, dispense, piston, tip_off, tip_on, trip

HANDLING = NUMBERS["handling of a command"].value


def steps(ride, n=400):
    return [ride.at(ride.seconds * k / n) for k in range(n + 1)]


# ---------------------------------------------------------------- against the times of the real robot
@pytest.mark.parametrize("mm, seconds", ((1, 0.132), (10, 0.285), (100, 0.730)))
def test_a_channel_to_the_front_takes_as_long_as_the_real_one(mm, seconds):
    assert Ride(mm, *VENUS.y).seconds + HANDLING == pytest.approx(seconds, rel=0.04)


def test_a_channel_up_or_down_takes_as_long_as_the_real_one():
    """Only the difference: what the command takes beside the way is not said for this one."""
    assert Ride(10, *VENUS.z).seconds - Ride(1, *VENUS.z).seconds == pytest.approx(0.338 - 0.185, abs=0.002)


@pytest.mark.parametrize("short, long, more", ((1, 10, 0.30), (10, 100, 0.50)))
def test_the_arm_is_right_to_a_twentieth_of_a_second(short, long, more):
    """That is 17 and 7 % of these short ways: a jerk alone does not describe the real arm better."""
    assert Ride(long, *VENUS.x).seconds - Ride(short, *VENUS.x).seconds == pytest.approx(more, abs=0.055)


@pytest.mark.parametrize("moving, longer", ((4, 0.300), (7, 0.690), (8, 0.760)))
def test_channels_that_start_one_by_one_take_as_much_longer_as_the_real_ones(moving, longer):
    starts = [(0, 400 - 20 * k, 200) for k in range(8)]
    ends = [(x, y - 5 if k < moving else y, z) for k, (x, y, z) in enumerate(starts)]
    alone = Ride(5, *PYLABROBOT.y).seconds
    assert trip(starts, ends).seconds - alone == pytest.approx(longer, abs=0.035)


def test_y_and_z_are_as_fast_as_pylabrobot_sets_them():
    """Read from the installed package: a new version with other speeds is seen here."""
    pipettes = STARlet(simulation=True).pipettes
    assert PYLABROBOT.y[:2] == (pipettes.default_y_speed, 926) and pipettes.default_y_acceleration_level == 4
    assert PYLABROBOT.z == (pipettes.default_z_speed, pipettes.default_z_acceleration, None)
    assert PYLABROBOT == (PYLABROBOT.x, (275, 926, None), (125, 800, None))


# ---------------------------------------------------------------- a way, long or short
@pytest.mark.parametrize("drive", (PYLABROBOT.x, PYLABROBOT.y, PYLABROBOT.z, (2.0, 800.0, None), (600.0, 500.0, 3210.0)))
@pytest.mark.parametrize("way", (0.2, 3, -9, 40, -118, 700))
def test_a_ride_obeys_its_limits_and_ends_where_it_should(drive, way):
    speed, acceleration, jerk = drive
    ride, n = Ride(way, *drive), 4000
    places, dt = [abs(ride.at(ride.seconds * k / n)) for k in range(n + 1)], ride.seconds / n
    speeds = [(b - a) / dt for a, b in zip(places, places[1:])]
    pushes = [(b - a) / dt for a, b in zip(speeds, speeds[1:])]
    assert ride.at(0) == 0 and ride.at(ride.seconds) == way and ride.at(ride.seconds + 5) == way and ride.at(-1) == 0
    assert min(speeds) > -1e-6 and max(speeds) <= speed * 1.001
    assert max(map(abs, pushes)) <= acceleration * 1.01
    if jerk:
        assert max(abs(b - a) / dt for a, b in zip(pushes, pushes[1:])) <= jerk * 1.05
    assert places[n // 2] == pytest.approx(abs(way) / 2, rel=1e-3)                  # it brakes as it starts


def test_a_short_way_never_reaches_the_full_speed():
    assert Ride(10, 300, 900).top_speed == pytest.approx(math.sqrt(10 * 900))
    assert Ride(10, 300, 900).seconds > 10 / 300 * 5
    assert Ride(500, 300, 900).top_speed == 300


def test_no_way_takes_no_time():
    assert Ride(0, 300, 900).seconds == 0 and Ride(0, 600, 1297, 3210).at(1) == 0
    still = trip([(1, 2, 3)], [(1, 2, 3)])
    assert still.seconds == 0 and still.at(0) == [(1, 2, 3)]


# ---------------------------------------------------------------- the axes together
STARTS = [(0, 0, 0)] + [(5, 145.8 - 9 * k, 110) for k in range(8)]                  # the arm, and eight channels low over the tips
ENDS = [(108, 0, 0)] + [(5, y, 90) for y in (151.3, 142.3, 133.3, 124.3, 105.7, 96.7, 87.7, 78.7)]


def test_up_then_across_then_down():
    """In the page the way up is a stretch of its own; here both have to rise first, because one of them stands lower than it will."""
    starts, ends = [(0, 0, 0), (5, 100, 50)], [(100, 0, 0), (5, 130, 80)]
    way = trip(starts, ends)
    for k in range(401):
        (x, _, _), (_, y, z) = way.at(way.seconds * k / 400)
        if x > 0.001 or y > 100.001:
            assert z == 80
    way = trip(ends, starts)                                                        # and the other way round: across first, then down
    for k in range(401):
        (x, _, _), (_, y, z) = way.at(way.seconds * k / 400)
        if z < 79.999:
            assert (x, y) == (0, 100)


def test_arm_and_channels_go_at_the_same_time():
    way = trip(STARTS, ENDS)
    across = max(Ride(108, *PYLABROBOT.x).seconds, 7 * NUMBERS["delay from channel to channel"].value + Ride(6, *PYLABROBOT.y).seconds)
    assert way.seconds == pytest.approx(across + Ride(20, *PYLABROBOT.z).seconds, abs=0.02)
    assert way.at(way.seconds) == ENDS


@pytest.mark.parametrize("one_by_one", (True, False))
@pytest.mark.parametrize("back", (False, True))
def test_channels_never_come_nearer_than_nine_millimetres(one_by_one, back):
    """Whoever goes ahead starts first: else a channel would run into its neighbour, which still waits."""
    for shift in (-60, -3, 0, 4, 80):
        starts, ends = [(0, 300 - 9 * k, 0) for k in range(8)], [(0, 300 + shift - 9 * k - (9.6 if k > 3 else 0), 0) for k in range(8)]
        way = trip(*((ends, starts) if back else (starts, ends)), one_by_one=one_by_one)
        for n in range(301):
            ys = [y for _, y, _ in way.at(way.seconds * n / 300)]
            assert min(a - b for a, b in zip(ys, ys[1:])) >= 9 - 1e-6


def test_the_speed_of_the_command_counts():
    slow = trip([(0, 0, 50)], [(0, 0, 60)], speeds=[{"z": 2.0}])                    # out of the liquid, as PyLabRobot sends it
    assert slow.seconds == pytest.approx(5.0, abs=0.01)
    assert trip([(0, 0, 50)], [(0, 0, 60)], speeds=[{"z": None}]).seconds == trip([(0, 0, 50)], [(0, 0, 60)]).seconds


def test_into_a_tip_the_last_millimetres_are_slow():
    plain, press = trip([(0, 0, 100)], [(0, 0, 0)]), trip([(0, 0, 100)], [(0, 0, 0)], press=8)
    assert press.seconds - plain.seconds == pytest.approx(8 / 11.5, abs=0.1)
    assert press.at(press.seconds) == [(0, 0, 0)]


# ---------------------------------------------------------------- what a command takes beside its ways
@pytest.mark.parametrize("stay, before, below", ((tip_on(), 1.2, 2.5), (tip_off(), 1.2, 2.8), (aspirate(50, 100), 1.15, 0.5), (dispense(50, 100), 1.5, 0.5)))
def test_the_waiting_times_are_those_of_a_real_robot_driven_by_pylabrobot(stay, before, below):
    assert stay.before == pytest.approx(before, abs=0.05) and stay.seconds - stay.before == pytest.approx(below, abs=0.05)
    assert stay.ahead + stay.over == pytest.approx(stay.before) and stay.over == pytest.approx(0.36, abs=0.07)


def test_eight_tips_take_as_long_as_the_logs_say_if_the_channels_come_one_by_one():
    """Two sources that do not know of each other: the videos with 3 and 4 tips, and the 4.42 s of the logs for the whole pick-up without its ways."""
    assert tip_on().seconds + 7 * NUMBERS["tip, from channel to channel"].value == pytest.approx(4.42, abs=0.5)


def test_volume_flow_and_mixing_count():
    draw = aspirate(volume=55.1, flow=100, settle=1.0)
    assert (draw.flow, draw.settle, draw.mix) == (pytest.approx(0.551), 1.0, 0)
    assert aspirate(volume=50, flow=100, mix=(3, 40, 80)).mix == pytest.approx(0.979 * 3 + 0.557 * 3)
    assert aspirate(volume=50, flow=100, transport_air=5).before - aspirate(volume=50, flow=100).before == pytest.approx(0.338, abs=0.001)


# ---------------------------------------------------------------- waiting on the way, and stairs
def test_the_robot_waits_above_and_once_more_over_the_place():
    starts, ends, stay = [(0, 0, 0), (5, 100, 50)], [(100, 0, 0), (5, 100, 20)], Stay(before=1.2)
    way, plain = trip(starts, ends, stay=stay), trip(starts, ends)
    assert way.seconds == pytest.approx(plain.seconds + 1.2)
    across = Ride(100, *PYLABROBOT.x).seconds
    assert way.at(stay.ahead)[0][0] == 0 and way.at(stay.ahead + across + 0.001)[0][0] == 100
    assert way.at(stay.ahead + across + stay.over)[1][2] == 50 and way.at(way.seconds) == ends


def test_at_the_same_place_it_waits_all_at_once():
    """The second liquid command in one well: up, wait, down."""
    way = trip([(5, 100, 50)], [(5, 100, 20)], stay=Stay(before=1.5))
    assert way.at(1.5) == [(5, 100, 50)] and way.seconds == pytest.approx(1.5 + Ride(30, *PYLABROBOT.z).seconds)


def test_into_tips_the_channels_go_like_stairs_the_rear_one_first():
    lag = NUMBERS["tip, from channel to channel"].value
    starts, ends = [(5, 100 - 9 * k, 60) for k in range(4)], [(5, 100 - 9 * k, 0) for k in range(4)]
    together, stairs = trip(starts, ends, press=8), trip(starts, ends, press=8, stairs=lag)
    assert lag == 0.05 and stairs.seconds == pytest.approx(together.seconds + 3 * lag)
    zs = [z for _, _, z in stairs.at(0.4)]
    assert zs == sorted(zs) and [b - a for a, b in zip(zs, zs[1:])] == pytest.approx([125 * lag] * 3)         # about 6 mm, as in the video
    assert stairs.at(stairs.seconds) == ends


def test_channels_with_different_ways_down_press_each_at_its_own_time():
    way = trip([(5, 100, 60), (5, 91, 30)], [(5, 100, 0), (5, 91, 0)], press=8)
    alone = trip([(5, 91, 30)], [(5, 91, 0)], press=8)
    assert way.at(alone.seconds)[1][2] == pytest.approx(0, abs=1e-6)


def test_the_piston_moves_as_far_as_its_volume():
    assert piston(1000) == pytest.approx(58.3, abs=0.1)


def test_every_number_says_where_it_comes_from_and_how_sure_it_is():
    assert all(n.source and n.sure and n.unit for n in NUMBERS.values())
