"""A shared lab clock in its own process. It runs at `rate` x real time while anything works, and jumps
to the next wake-up time when every program task sleeps and every machine is idle. Knows no truth."""
import asyncio, json, sys, time

class Server:
    def __init__(self, rate): self.rate, self.sim0, self.real0 = rate, 0.0, time.perf_counter(); self.tasks, self.busy, self.sleep, self.jumped = set(), set(), {}, 0.0
    def now(self): return self.sim0 + (time.perf_counter() - self.real0) * self.rate
    def settle(self):
        """Wake who is due; jump if all is quiet."""
        while self.sleep:
            who, (until, fut) = min(self.sleep.items(), key=lambda kv: kv[1][0]); now = self.now()
            if until > now:
                if self.busy or set(self.sleep) != self.tasks:
                    asyncio.get_running_loop().call_later((until - now) / self.rate, self.settle); return
                self.jumped += until - now; self.sim0, self.real0 = until, time.perf_counter()
            del self.sleep[who]; fut.set_result(None)
            if self.sleep and min(u for u, _ in self.sleep.values()) > until: return    # let it act first
    async def client(self, r, w):
        while line := await r.readline():
            m = json.loads(line); op, who = m["op"], m.get("who")
            if op == "join": self.tasks.add(who)
            if op == "leave": self.tasks.discard(who)
            if op == "busy": self.busy.add(who)
            if op == "idle": self.busy.discard(who)
            fut = None
            if op == "sleep": fut = asyncio.get_running_loop().create_future(); self.sleep[who] = (m["until"], fut)
            self.settle()
            if fut: await fut
            w.write((json.dumps({"now": self.now(), "jumped": self.jumped}) + "\n").encode()); await w.drain()
        w.close()

class Clock:
    """One connection per task. With a real lab, replace by the wall clock: same three calls."""
    @classmethod
    async def join(cls, port, who, op="join"):
        self = cls(); self.who = who; self.r, self.w = await asyncio.open_connection("127.0.0.1", port)
        if op: await self.call(op)
        return self
    async def call(self, op, **kw):
        self.w.write((json.dumps({"op": op, "who": self.who, **kw}) + "\n").encode()); return json.loads(await self.r.readline())
    async def now(self): return (await self.call("now"))["now"]
    async def sleep_until(self, t): return (await self.call("sleep", until=t))["now"]
    async def leave(self): await self.call("leave"); self.w.close()

async def main(rate):
    c = Server(rate); s = await asyncio.start_server(c.client, "127.0.0.1", 0)
    print(json.dumps({"ready": "clock", "port": s.sockets[0].getsockname()[1]}), flush=True); await s.serve_forever()
if __name__ == "__main__": asyncio.run(main(float(sys.argv[1])))
