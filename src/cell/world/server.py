"""The world as a process:  python -m src.cell.world.server

It reads {"token": ..., "room": "g"} from standard input. The first question of a connection must be
{"op": "hello", "token": ...}; without the right token every answer is an error. After that "op" is
the name of a method of `World`, and the answer is {"result": what it returns}.
"""

import asyncio
import hmac

from ..net import read_secret, serve_json
from ..rooms.room import Room
from .model import World

QUESTIONS = ("put", "grip", "release", "transfer", "expose", "at", "where", "plates", "held_by")


class WorldServer:
    def __init__(self, secret: dict):
        self._token = secret.get("token")
        if not isinstance(self._token, str) or not self._token:
            raise ValueError("the world does not start without a token")
        if "room" not in secret:
            raise ValueError("the world does not start without a room")
        self._world = World(Room.load(secret["room"]))

    async def handle(self, message: dict, session: dict) -> dict:
        op = message.pop("op", None)
        if op == "hello":
            session["known"] = self._is_right(message.get("token"))
        if not session.get("known"):
            raise PermissionError("wrong token, or none")
        if op == "hello":
            return {}
        if op == "journal":
            return {"result": self._world.journal}
        if op not in QUESTIONS:
            raise ValueError(f"unknown question {op!r}")
        return {"result": getattr(self._world, op)(**message)}

    def _is_right(self, token) -> bool:
        return isinstance(token, str) and hmac.compare_digest(token.encode(), self._token.encode())


async def main() -> None:
    world = WorldServer(read_secret())
    await serve_json(world.handle, "world")


if __name__ == "__main__":
    asyncio.run(main())
