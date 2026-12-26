"""The arm's socket, without a network: the test itself hands over what the arm would say."""

import asyncio

import pytest

from src.cell.control.arm_line import ArmMessages, PatientSocket


@pytest.fixture
async def io():
    io = PatientSocket(human_readable_device_name="arm", host="127.0.0.1", port=1)
    io._reader = asyncio.StreamReader()
    return io


@pytest.mark.parametrize("steps", range(8))
async def test_who_gives_up_is_heard_even_if_the_answer_comes_at_that_moment(io, steps):
    """`asyncio.wait_for` in the plain socket forgets such a cancellation, and the driver would go on for ever."""
    reading = asyncio.create_task(io.readline())
    for _ in range(5):
        await asyncio.sleep(0)
    io._reader.feed_data(b"0 1\r\n")
    for _ in range(steps):
        await asyncio.sleep(0)
    if not reading.done():
        reading.cancel()
        with pytest.raises(asyncio.CancelledError):
            await reading


async def test_the_patience_and_the_limit_of_a_single_call(io):
    io.patience = 0.02
    with pytest.raises(TimeoutError):
        await io.readline()
    io.patience = 5
    with pytest.raises(TimeoutError):
        await io.readline(timeout=0.02)
    io._reader.feed_data(b"0 1\r\n")
    assert await io.readline() == b"0 1\r\n", "the calls before did not take anything out of the line"


def test_polls_are_shown_only_if_something_is_wrong_with_them():
    messages = ArmMessages()
    for sent, received in (("state", "0 3"), ("home", "0"), ("wherej", "0 1 2 3"), ("state", "-1046 *no power*")):
        messages.sent(sent)
        messages.received(received)
    messages.sent("state")
    assert messages.lines() == ["> home", "< 0", "> state", "< -1046 *no power*", "> state"]
