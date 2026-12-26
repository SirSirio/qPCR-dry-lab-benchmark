"""The world from another process: the methods of `World`, awaited. For mocks and the referee's side only.

    async with await WorldClient.connect(port, token) as world:
        plate = await world.grip(2325, 1410, 520, 90, t=now)

A wrong request (unknown place, name used twice) raises RemoteError with the world's own text.
"""

from ..net import JsonClient


class WorldClient:
    def __init__(self, connection: JsonClient):
        """Use `await WorldClient.connect(port, token)` instead."""
        self._connection = connection

    @classmethod
    async def connect(cls, port: int, token: str) -> "WorldClient":
        connection = await JsonClient.connect(port)
        try:
            await connection.call("hello", token=token)
        except BaseException:
            await connection.close()
            raise
        return cls(connection)

    async def put(self, plate: str, place: str, t: float | None = None) -> None:
        await self._ask("put", plate=plate, place=place, t=t)

    async def grip(self, x: float, y: float, z: float, yaw: float, t: float | None = None) -> str | None:
        return await self._ask("grip", x=x, y=y, z=z, yaw=yaw, t=t)

    async def release(self, x: float, y: float, z: float, yaw: float, t: float | None = None) -> str:
        return await self._ask("release", x=x, y=y, z=z, yaw=yaw, t=t)

    async def transfer(self, machine: str, src: str, dst: str, t: float | None = None) -> str:
        return await self._ask("transfer", machine=machine, src=src, dst=dst, t=t)

    async def expose(self, station: str, place: str | None, t: float | None = None) -> None:
        await self._ask("expose", station=station, place=place, t=t)

    async def at(self, place: str) -> str | None:
        return await self._ask("at", place=place)

    async def where(self, plate: str) -> str | None:
        return await self._ask("where", plate=plate)

    async def held_by(self) -> str | None:
        return await self._ask("held_by")

    async def plates(self) -> dict[str, dict]:
        return await self._ask("plates")

    async def journal(self) -> list[dict]:
        """Every act since the start."""
        return await self._ask("journal")

    async def close(self) -> None:
        await self._connection.close()

    async def __aenter__(self) -> "WorldClient":
        return self

    async def __aexit__(self, *error) -> None:
        await self.close()

    async def _ask(self, op: str, **fields):
        return (await self._connection.call(op, **fields))["result"]
