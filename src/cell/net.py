"""How our own processes talk: one JSON object per line, over TCP, only on this computer.

A server process looks like this. Its state is made inside `main`, because asyncio objects belong
to the running loop:

    async def main():
        clock = ClockServer(read_secret())
        await serve_json(clock.handle, "clock")

    asyncio.run(main())

On the wire the client adds an "id" to each question and the server repeats it in the answer, so
answers may come back in any order:

    {"op": "now", "id": 7}   ->   {"now": 12.5, "id": 7}   or   {"error": "...", "id": 7}
"""

import asyncio
import itertools
import json
import os
import sys
import traceback

LINE_LIMIT = 16 * 1024 * 1024       # bytes in one line; asyncio's own limit of 64 KiB is short for a long list


class RemoteError(Exception):
    """The server answered the question with an error; the connection still works."""


def read_secret() -> dict:
    """The one JSON line from standard input: ports and tokens that must not stand on the command line.

    Reads only that line, so the starter may keep the pipe open.
    """
    line = sys.stdin.buffer.readline()
    try:
        secret = json.loads(line)
    except ValueError:
        secret = None
    if not isinstance(secret, dict):        # the line itself is not shown: it may hold a token
        raise ValueError("expected one JSON object on standard input, {} if there is nothing secret")
    return secret


def announce(name: str, port: int) -> None:
    """Tell the starter that this process is ready, and on which port."""
    print(json.dumps({"ready": name, "port": port}), flush=True)


def end_if_deaf() -> None:
    """End this process, with a line in its log, when it cannot listen any more. For every server.

    Python 3.10 on Windows stops listening for good if a client is gone again before it was let in. The old
    connections go on, so the server would look healthy and refuse every new client.
    """
    def notice(loop, context):
        loop.default_exception_handler(context)
        if context.get("message") == "Accept failed on a socket":       # asyncio's own words
            print("no new client can connect to this server any more, so it ends", file=sys.stderr, flush=True)
            os._exit(1)     # at once: tidying up could wait for a client

    asyncio.get_running_loop().set_exception_handler(notice)


async def serve_json(handle, name: str) -> None:
    """Answer questions on a free port of 127.0.0.1 until the process is stopped.

    `await handle(message, session)` gets the question without its "id" and returns the answer, a dict.
    An exception in it becomes the answer {"error": text}. Handlers start in the order of the lines,
    but may overlap: a slow one does not hold up the next.

    `session` is a dict of one connection, free for the handler's own notes. session["closed"] is an
    asyncio.Event that is set when the client goes away. Then the handlers that still run for this
    client are cancelled. To clean up later than that, start a task of your own that waits for it.
    """
    async def serve_client(reader, writer):
        await _serve_client(handle, reader, writer)

    end_if_deaf()
    server = await asyncio.start_server(serve_client, "127.0.0.1", 0, limit=LINE_LIMIT)
    announce(name, server.sockets[0].getsockname()[1])
    await server.serve_forever()


async def _serve_client(handle, reader, writer) -> None:
    session = {"closed": asyncio.Event()}
    running = set()         # also keeps the tasks alive: asyncio itself does not hold on to them
    try:
        while (line := await reader.readline()).endswith(b"\n"):    # anything else is the end
            task = asyncio.create_task(_answer(handle, line, session, writer))
            running.add(task)
            task.add_done_callback(running.discard)
    except (OSError, ValueError):
        pass                # the client was killed, or sent a line above the limit
    finally:
        session["closed"].set()
        for task in running:
            task.cancel()
        writer.close()


async def _answer(handle, line: bytes, session: dict, writer) -> None:
    number = None
    try:
        message = json.loads(line)
        if not isinstance(message, dict):
            raise ValueError("a question must be a JSON object")
        number = message.pop("id", None)
        answer = _line({**await handle(message, session), "id": number})
    except asyncio.CancelledError:
        if session["closed"].is_set():
            raise
        answer = _line({"error": "the question was cancelled in the server", "id": number})
    except Exception as error:
        traceback.print_exc()       # for the private log of this process
        answer = _line({"error": str(error) or type(error).__name__, "id": number})
    writer.write(answer)


def _line(message: dict) -> bytes:
    return json.dumps(message).encode() + b"\n"


class JsonClient:
    """One connection to a `serve_json` process. Many tasks may call at the same time."""

    def __init__(self, reader, writer):
        """Use `await JsonClient.connect(port)` instead."""
        self._writer = writer
        self._numbers = itertools.count(1)
        self._waiting: dict[int, asyncio.Future] = {}
        self._open = True
        self._reading = asyncio.create_task(self._read_answers(reader))

    @classmethod
    async def connect(cls, port: int) -> "JsonClient":
        return cls(*await asyncio.open_connection("127.0.0.1", port, limit=LINE_LIMIT))

    async def call(self, op: str, **fields) -> dict:
        """Ask one question and wait for its answer, however long the server takes.

        Raises RemoteError if the server answers with an error, ConnectionError if the connection
        ends. A caller that is cancelled stops waiting; the server is not told and works on.
        """
        if "id" in fields:
            raise ValueError('"id" is used by the connection itself; choose another field name')
        if not self._open:
            raise ConnectionError("the connection is closed")
        number = next(self._numbers)
        question = _line({"op": op, **fields, "id": number})
        self._waiting[number] = asyncio.get_running_loop().create_future()
        try:
            self._writer.write(question)
            answer = await self._waiting[number]
        finally:
            del self._waiting[number]
        if "error" in answer:
            raise RemoteError(answer["error"])
        return answer

    def tell(self, op: str, **fields) -> None:
        """Send without waiting for an answer. An error, or a closed connection, goes unnoticed.

        For cleaning up where a program cannot wait: in a cancelled task, or in a callback.
        """
        if self._open:
            self._writer.write(_line({"op": op, **fields}))

    async def close(self) -> None:
        """End the connection. Calls that still wait get ConnectionError."""
        self._reading.cancel()
        await asyncio.gather(self._reading, return_exceptions=True)
        self._end()             # a task cancelled before its first step never reaches its own `finally`
        try:
            await self._writer.wait_closed()
        except OSError:
            pass                # the server was gone already

    async def _read_answers(self, reader) -> None:
        try:
            while (line := await reader.readline()).endswith(b"\n"):
                answer = json.loads(line)
                waiting = self._waiting.get(answer.pop("id", None))
                if waiting and not waiting.done():      # else: the caller gave up in the meantime
                    waiting.set_result(answer)
        except (OSError, ValueError):
            pass                # the server was killed, or did not send JSON lines
        finally:
            self._end()

    def _end(self) -> None:
        self._open = False
        for waiting in self._waiting.values():
            if not waiting.done():
                waiting.set_exception(ConnectionError("the connection ended before the answer came"))
        self._writer.close()
