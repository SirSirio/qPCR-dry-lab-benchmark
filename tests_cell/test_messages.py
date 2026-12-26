"""What was said on the wire, with PyLabRobot's own unmodified Socket and Serial."""

import asyncio

from pylabrobot.io.serial import Serial
from pylabrobot.io.socket import Socket

from src.cell.control.messages import MessageLog, attach
from src.cell.control.plr import install_serial_seam


async def machine(*pieces: bytes):
    """A server that answers the first bytes it hears with these pieces, one after the other."""
    async def serve(reader, writer):
        await reader.read(100)
        for piece in pieces:
            writer.write(piece)
            await writer.drain()
            await asyncio.sleep(0.01)
        await reader.read()
        writer.close()
    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    return server, server.sockets[0].getsockname()[1]


def test_only_the_newest_lines_are_kept():
    messages = MessageLog(limit=2)
    messages.sent("home")
    messages.received("ACK! home 1")
    messages.received("OK! home 1")
    assert messages.lines() == ["< ACK! home 1", "< OK! home 1"]


def test_the_list_belongs_to_the_caller():
    messages = MessageLog()
    messages.sent("home")
    messages.lines().clear()
    assert messages.lines() == ["> home"]


async def test_a_driver_on_the_network():
    server, port = await machine(b"0 1 2\r\n", b"second\r\n", b"third\r\n")
    io, messages = Socket("arm", "127.0.0.1", port), MessageLog()
    attach(messages, io)            # before `setup`, so that nothing is missed
    await io.setup()
    await io.write(b"wherej\n", timeout=5)
    assert await io.readline() == b"0 1 2\r\n", "the driver gets what it always got"
    assert await io.readuntil(b"\n") == b"second\r\n"
    assert await io.read_exact(7) == b"third\r\n"
    assert messages.lines() == ["> wherej", "< 0 1 2", "< second", "< third"]
    await io.stop()
    server.close()


async def test_a_driver_with_a_serial_cable_that_reads_letter_by_letter():
    install_serial_seam()
    server, port = await machine(b"bs ", b"80\r")
    io, messages = Serial("incubator", port=f"socket://127.0.0.1:{port}", timeout=1), MessageLog()
    attach(messages, io)
    await io.setup()
    await io.write(b"ch:bs\r")
    answer = b""
    while not answer.endswith(b"\r"):
        answer += await io.read(1)
    assert (answer, messages.lines()) == (b"bs 80\r", ["> ch:bs", "< bs 80"])
    await io.stop()
    server.close()


async def test_each_machine_has_its_own_list():
    (one, port_one), (two, port_two) = await machine(b"one\n"), await machine(b"two\n")
    logs = []
    for port in (port_one, port_two):
        io, messages = Socket("m", "127.0.0.1", port), MessageLog()
        attach(messages, io)
        await io.setup()
        await io.write(b"hello\n")
        await io.readline()
        await io.stop()
        logs.append(messages.lines())
    assert logs == [["> hello", "< one"], ["> hello", "< two"]]
    one.close()
    two.close()
