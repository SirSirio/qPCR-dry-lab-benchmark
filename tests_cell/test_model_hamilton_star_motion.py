"""How long the arm and the channels of the STARlet take, and where they are on the way. No viewer, no clock, no internet.

The times of the real robot stand in a table of PyLabRobot's pull request 1470; its logs themselves are not public. The numbers of
motion.py were fitted to the same logs, so this shows that the arithmetic is right, and not that another robot is as fast.
"""

import math

import pytest

from src.plr_models.hamilton_star.motion import NUMBERS, PYLABROBOT, VENUS, Ride, aspirate, dispense, piston, tip_off, tip_on, trip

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
def test_the_waiting_times_are_those_of_the_logs():
    assert tip_on().seconds == pytest.approx(4.42, abs=0.01) and tip_off().seconds == pytest.approx(5.01, abs=0.01)
    draw = aspirate(volume=55.1, flow=100, settle=1.0)
    assert (draw.before, draw.flow, draw.settle, draw.mix) == (pytest.approx(1.879), pytest.approx(0.551), 1.0, 0)
    assert aspirate(volume=50, flow=100, mix=(3, 40, 80)).mix == pytest.approx(0.979 * 3 + 0.557 * 3)
    assert dispense(volume=60, flow=120).flow == pytest.approx(0.5)


def test_the_piston_moves_as_far_as_its_volume():
    assert piston(1000) == pytest.approx(58.3, abs=0.1)


def test_every_number_says_where_it_comes_from_and_how_sure_it_is():
    assert all(n.source and n.sure and n.unit for n in NUMBERS.values())
