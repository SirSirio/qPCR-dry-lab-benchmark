"""A small server process for test_net.py: every operation shows one property of `serve_json`."""

import asyncio

from src.cell.net import read_secret, serve_json


class Server:
    def __init__(self, secret: dict):
        self.secret = secret
        self.gates: dict[str, asyncio.Event] = {}
        self.gone = asyncio.Event()                                  # a watched client went away
        self.cancelled = asyncio.get_running_loop().create_future()  # how a pending handler ended
        self.watchers = []

    def gate(self, name: str) -> asyncio.Event:
        return self.gates.setdefault(name, asyncio.Event())

    async def watch(self, session: dict) -> None:
        await session["closed"].wait()
        self.gone.set()

    async def handle(self, message: dict, session: dict) -> dict:
        op = message["op"]
        if op == "echo":
            return {"message": message}
        if op == "secret":
            return self.secret
        if op == "count":                       # the session belongs to one connection
            session["count"] = session.get("count", 0) + 1
            return {"count": session["count"]}
        if op == "wait":
            await self.gate(message["gate"]).wait()
            return {"gate": message["gate"]}
        if op == "open":
            self.gate(message["gate"]).set()
            return {}
        if op == "fail":
            raise ValueError(message["text"])
        if op == "fail without text":
            raise asyncio.TimeoutError
        if op == "cancelled inside":
            raise asyncio.CancelledError
        if op == "not json":
            return {"answer": object()}
        if op == "watch me":
            self.watchers.append(asyncio.create_task(self.watch(session)))
            return {}
        if op == "wait until gone":
            await self.gone.wait()
            return {}
        if op == "wait for ever":
            try:
                await asyncio.Event().wait()
            finally:
                self.cancelled.set_result(session["closed"].is_set())
        if op == "how did it end":
            return {"closed_first": await asyncio.shield(self.cancelled)}
        raise ValueError(f"unknown op {op!r}")


async def main():
    await serve_json(Server(read_secret()).handle, "test server")


if __name__ == "__main__":
    asyncio.run(main())
