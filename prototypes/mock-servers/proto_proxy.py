"""A fault-injecting proxy for a CRLF line protocol. Stands between the driver and the machine.

argv: machine_port plan.json sealed_log.jsonl
Each rule: {"id", "match": regex on the command, "nth": which matching command, "effect", ...}
  request            {"send": "..."}          the machine gets another command; the echo is put back
  press_abort_after  {"seconds": x}           somebody presses the machine's abort button
  drop_terminator    {}                       the action is done, the last line of the reply is lost
  delay              {"seconds": x}           the last line of the reply comes late
  cut_after          {"seconds": x}           the connection closes while the machine works
"""
import asyncio, json, re, sys

MACHINE, PLAN, LOG = int(sys.argv[1]), json.load(open(sys.argv[2])), sys.argv[3]
END = re.compile(rb"^(OK!|ERROR!|ABORTED!)\s")
seen = {rule["id"]: 0 for rule in PLAN}

def seal(**entry):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")

def pick(command):
    hit = None
    for rule in PLAN:
        if re.search(rule["match"], command):
            seen[rule["id"]] += 1
            if hit is None and seen[rule["id"]] == rule.get("nth", 1):
                hit = rule
    return hit

async def press_abort(delay):
    await asyncio.sleep(delay)
    r, w = await asyncio.open_connection("127.0.0.1", MACHINE)
    w.write(b"abort\r\n"); await w.drain()
    while not END.match(await r.readline()): pass
    w.close()

async def client(cr, cw):
    mr, mw = await asyncio.open_connection("127.0.0.1", MACHINE)
    try:
        while line := await cr.readline():
            command = line.strip().decode("ascii", "replace")
            rule = pick(command); effect = rule["effect"] if rule else None
            sent = rule["send"] if effect == "request" else command
            if rule: seal(fault=rule["id"], effect=effect, driver_sent=command, machine_got=sent)
            side = None
            if effect == "press_abort_after": side = asyncio.create_task(press_abort(rule["seconds"]))
            if effect == "cut_after":
                side = asyncio.get_running_loop().call_later(rule["seconds"], cw.transport.abort)
            mw.write(sent.encode() + b"\r\n"); await mw.drain()
            while True:
                reply = await mr.readline()
                if not reply: return
                last = bool(END.match(reply))
                reply = reply.replace(sent.encode(), command.encode())
                if last and effect == "delay": await asyncio.sleep(rule["seconds"])
                if not (last and effect == "drop_terminator"):
                    cw.write(reply); await cw.drain()
                if last: break
    except (ConnectionError, asyncio.CancelledError): pass
    finally: cw.close(); mw.close()

async def main():
    s = await asyncio.start_server(client, "127.0.0.1", 0)
    print(json.dumps({"ready": "proxy", "port": s.sockets[0].getsockname()[1]}), flush=True)
    await s.serve_forever()

asyncio.run(main())
