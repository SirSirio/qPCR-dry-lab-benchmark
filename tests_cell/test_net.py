"""JSON lines over TCP, between real processes."""

import asyncio
import json
import socket
import struct
import subprocess
import sys
import time

import pytest

from src.cell.net import LINE_LIMIT, JsonClient, RemoteError
from tests_cell.conftest import ROOT

SERVER = "tests_cell.net_server"
LIMIT = 10      # real seconds; only a broken program ever waits this long


async def soon(awaitable):
    return await asyncio.wait_for(awaitable, LIMIT)


async def ask_raw(port: int, *lines: bytes) -> list[dict]:
    """Send raw lines and read as many answers: what a client that is not ours would see."""
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    try:
        writer.write(b"".join(lines))
        return [json.loads(await soon(reader.readline())) for _ in lines]
    finally:
        writer.close()


async def test_a_call_carries_its_fields_and_comes_back(start_module):
    _, port = start_module(SERVER)
    client = await JsonClient.connect(port)
    answer = await soon(client.call("echo", plate="plate 1", place="incubator", temperature="37 °C"))
    assert answer == {"message": {"op": "echo", "plate": "plate 1", "place": "incubator", "temperature": "37 °C"}}
    await client.close()


async def test_a_later_question_may_be_answered_first(start_module):
    _, port = start_module(SERVER)
    client = await JsonClient.connect(port)
    first = asyncio.create_task(client.call("wait", gate="A"))
    second = asyncio.create_task(client.call("wait", gate="B"))
    await soon(client.call("open", gate="B"))
    assert await soon(second) == {"gate": "B"}
    assert not first.done()
    await soon(client.call("open", gate="A"))
    assert await soon(first) == {"gate": "A"}
    await client.close()


async def test_many_tasks_share_one_connection(start_module):
    _, port = start_module(SERVER)
    client = await JsonClient.connect(port)
    answers = await soon(asyncio.gather(*(client.call("echo", n=n) for n in range(500))))
    assert [answer["message"]["n"] for answer in answers] == list(range(500))
    await client.close()


async def test_a_handler_that_raises_gives_remote_error_and_the_connection_lives_on(start_module):
    _, port = start_module(SERVER)
    client = await JsonClient.connect(port)
    with pytest.raises(RemoteError, match="^no plate at incubator$"):
        await soon(client.call("fail", text="no plate at incubator"))
    with pytest.raises(RemoteError, match="TimeoutError"):       # an error without a text still says something
        await soon(client.call("fail without text"))
    with pytest.raises(RemoteError, match="cancelled"):          # and nobody waits for ever
        await soon(client.call("cancelled inside"))
    with pytest.raises(RemoteError, match="serializable"):
        await soon(client.call("not json"))
    assert await soon(client.call("open", gate="A")) == {}
    await client.close()


async def test_a_broken_line_does_not_stop_the_server(start_module):
    _, port = start_module(SERVER)
    good = b'{"op": "echo", "id": 7}\n'
    too_long = b'"' + b"x" * LINE_LIMIT + b'"\n'
    answers = await ask_raw(port, b"{not json\n", b"[1, 2]\n", b"\xff\xfe\n", good)
    assert ["error" in answer for answer in answers] == [True, True, True, False]
    assert answers[3]["id"] == 7
    with pytest.raises((ConnectionError, json.JSONDecodeError)):    # a line without an end: this one client is dropped
        await ask_raw(port, too_long, good)
    assert (await ask_raw(port, good))[0]["id"] == 7


async def test_each_connection_has_its_own_session(start_module):
    _, port = start_module(SERVER)
    one, two = await JsonClient.connect(port), await JsonClient.connect(port)
    assert [(await soon(c.call("count")))["count"] for c in (one, one, two)] == [1, 2, 1]
    await one.close()
    await two.close()


async def test_a_client_that_vanishes_closes_its_session_and_ends_its_handlers(start_module):
    _, port = start_module(SERVER)
    script = ("import asyncio, sys\n"
              "from src.cell.net import JsonClient\n"
              "async def main():\n"
              "    client = await JsonClient.connect(int(sys.argv[1]))\n"
              "    pending = asyncio.create_task(client.call('wait for ever'))\n"
              "    await client.call('watch me')\n"
              "    print('connected', flush=True)\n"
              "    await pending\n"
              "asyncio.run(main())\n")
    vanishing = subprocess.Popen([sys.executable, "-c", script, str(port)], cwd=ROOT, stdout=subprocess.PIPE)
    try:
        assert vanishing.stdout.readline().strip() == b"connected"
    finally:
        vanishing.kill()        # hard: the client cannot say goodbye
        vanishing.wait()
        vanishing.stdout.close()
    other = await JsonClient.connect(port)
    await soon(other.call("wait until gone"))
    assert await soon(other.call("how did it end")) == {"closed_first": True}
    await other.close()


async def test_waiting_calls_end_when_the_server_dies(start_module):
    process, port = start_module(SERVER)
    client = await JsonClient.connect(port)
    waiting = [asyncio.create_task(client.call("wait", gate=gate)) for gate in "AB"]
    await soon(client.call("echo"))         # both questions are at the server now
    process.kill()
    results = await soon(asyncio.gather(*waiting, return_exceptions=True))
    assert [isinstance(result, ConnectionError) for result in results] == [True, True]
    with pytest.raises(ConnectionError):    # and a new call does not wait for ever
        await soon(client.call("echo"))
    await client.close()


async def test_waiting_calls_end_when_the_client_is_closed(start_module):
    _, port = start_module(SERVER)
    client = await JsonClient.connect(port)
    waiting = asyncio.create_task(client.call("wait", gate="A"))
    await soon(client.call("echo"))
    await soon(client.close())
    with pytest.raises(ConnectionError):
        await soon(waiting)
    with pytest.raises(ConnectionError):
        await soon(client.call("echo"))
    await soon(client.close())              # closing twice is fine


async def test_a_call_that_is_given_up_does_not_disturb_the_others(start_module):
    _, port = start_module(SERVER)
    client = await JsonClient.connect(port)
    given_up = asyncio.create_task(client.call("wait", gate="A"))
    await soon(client.call("echo"))
    given_up.cancel()
    await asyncio.gather(given_up, return_exceptions=True)
    await soon(client.call("open", gate="A"))       # the late answer finds nobody
    assert (await soon(client.call("echo", n=1)))["message"]["n"] == 1
    await client.close()


async def test_the_secret_is_read_from_a_pipe_that_stays_open(start_module):
    secret = {"clock_port": 1, "world_port": 2, "token": "äöü"}
    process, port = start_module(SERVER, secret=secret)
    assert not process.stdin.closed
    client = await JsonClient.connect(port)
    assert await soon(client.call("secret")) == secret
    await client.close()


def test_a_wrong_secret_line_is_refused_without_showing_it():
    code = "from src.cell.net import read_secret; print(read_secret())"

    def read(line: bytes):
        return subprocess.run([sys.executable, "-c", code], input=line, capture_output=True, cwd=ROOT, timeout=LIMIT)

    assert read(b"{}\n").stdout.strip() == b"{}"
    for line in (b"", b"token-1234\n", b'["token-1234"]\n'):
        result = read(line)
        assert result.returncode != 0
        assert b"one JSON object" in result.stderr
        assert b"token-1234" not in result.stderr


async def test_the_field_name_id_is_reserved(start_module):
    _, port = start_module(SERVER)
    client = await JsonClient.connect(port)
    with pytest.raises(ValueError, match="id"):
        await client.call("echo", id=3)
    await client.close()


def test_the_ready_line_is_exactly_as_agreed():
    code = "from src.cell.net import announce; announce('clock', 5701)"
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, cwd=ROOT, timeout=LIMIT)
    assert json.loads(result.stdout) == {"ready": "clock", "port": 5701}
    assert result.stdout.count(b"\n") == 1


async def test_tell_does_not_wait_for_an_answer(start_module):
    _, port = start_module(SERVER)
    client = await JsonClient.connect(port)
    waiting = asyncio.create_task(client.call("wait", gate="A"))
    await asyncio.sleep(0)              # the question is on its way
    client.tell("fail", text="nobody hears this")
    client.tell("open", gate="A")
    assert await soon(waiting) == {"gate": "A"}
    await client.close()
    client.tell("open", gate="A")       # no error: there is nobody to tell any more


def reset_until_it_ends(process, port: int) -> str:
    """Clients that are gone again before the server has let them in, until it has had enough. Returns how it reacts."""
    end = time.monotonic() + LIMIT
    while process.poll() is None and time.monotonic() < end:
        client = socket.socket()
        client.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh", 1, 0))     # close = reset
        try:
            client.connect(("127.0.0.1", port))
        except OSError:
            time.sleep(0.01)            # it does not listen any more
        client.close()
    return "ended" if process.poll() is not None else "lives on and lets nobody in"


async def test_a_server_that_cannot_listen_any_more_ends_and_says_so(start_module, tmp_path):
    process, port = start_module(SERVER)
    assert reset_until_it_ends(process, port) == "ended"
    assert process.returncode == 1
    assert "no new client can connect" in next(tmp_path.glob("*net_server.log")).read_text()


@pytest.mark.parametrize("machine", [("cytomat", "--name", "incubator"), ("microspin",)])
async def test_a_mock_does_the_same(start_module, tmp_path, machine):
    """Not the arm: it listens anew for every client."""
    _, clock_port = start_module("src.cell.clock.server", "--speed", "200")
    _, world_port = start_module("src.cell.world.server", secret={"token": "secret", "room": "g"})
    name, *args = machine
    process, port = start_module(f"src.cell.mocks.{name}", *args,
                                 secret={"clock_port": clock_port, "world_port": world_port, "token": "secret"})
    assert reset_until_it_ends(process, port) == "ended"
    assert "no new client can connect" in next(tmp_path.glob(f"*{name}.log")).read_text()
