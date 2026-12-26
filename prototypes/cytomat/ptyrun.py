"""Linux: mock.py is a separate process; a pty is the 'cable'; driver gets the pty path. No seam."""
import asyncio, os, pty, socket, subprocess, sys, threading, time, tty, warnings
warnings.simplefilter("ignore")
here = os.path.dirname(os.path.abspath(__file__))
p = subprocess.Popen([sys.executable, here + "/mock.py", "5741", "0.05", "none"], stdout=subprocess.PIPE, text=True); p.stdout.readline()
m, s = pty.openpty(); tty.setraw(s); c = socket.create_connection(("127.0.0.1", 5741))
def pump(r, w):
    while True:
        d = r()
        if not d: return
        w(d)
threading.Thread(target=pump, args=(lambda: os.read(m, 256), c.sendall), daemon=True).start()
threading.Thread(target=pump, args=(lambda: c.recv(256), lambda d: os.write(m, d)), daemon=True).start()
from pylabrobot.legacy.storage.cytomat.cytomat import CytomatBackend
from pylabrobot.legacy.storage.cytomat.racks import _cytomat_rack
async def main():
    b = CytomatBackend("C2C_450_LIN", os.ttyname(s)); await b.set_racks([_cytomat_rack("a", 52, 7, "m", 47)])
    await b.setup(); print("port", os.ttyname(s), type(b.io._ser))
    print(await b.action_transfer_to_storage(b._racks[0].sites[0])); print("temperature", await b.get_temperature()); await b.stop()
asyncio.run(main()); p.kill()
