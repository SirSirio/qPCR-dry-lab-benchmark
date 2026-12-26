"""Does a mock survive when the supervisor is killed hard? With and without the job object."""
import subprocess, sys, time, os, socket
if len(sys.argv) > 1 and sys.argv[1] in ("job", "nojob"):
    from proto_supervisor import die_together, start
    if sys.argv[1] == "job": die_together()
    p, port = start("proto_machine.py", 200, log=os.devnull); print(port, flush=True); time.sleep(60)
def alive(port):
    try: socket.create_connection(("127.0.0.1", port), 0.5).close(); return True
    except OSError: return False
for how in ("nojob", "job"):
    s = subprocess.Popen([sys.executable, __file__, how], stdout=subprocess.PIPE, text=True); port = int(s.stdout.readline())
    before = alive(port); s.kill(); s.wait(); time.sleep(1.0); print(f"{how:6}: mock answers before kill {before}, 1 s after the supervisor was killed {alive(port)}  port {port}", flush=True)
