import asyncio


def run(coro):
    """Drive a coroutine from a sync test. pytest-asyncio is deliberately not installed."""
    return asyncio.run(coro)
