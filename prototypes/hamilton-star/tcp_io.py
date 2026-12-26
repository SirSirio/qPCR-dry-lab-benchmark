"""The whole seam: an IOBase that carries the driver's bytes to a TCP socket, one reply per read."""
import asyncio, socket
from pylabrobot.io.io import IOBase
class TcpTextIO(IOBase):
  def __init__(self, host, port, poll=0.5): self.host, self.port, self.poll, self.sock, self.buf, self.log = host, port, poll, None, b"", []
  async def setup(self): self.sock = socket.create_connection((self.host, self.port)); self.sock.settimeout(self.poll); self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
  async def stop(self): self.sock.close()
  async def write(self, data, timeout=None): self.log.append(">" + data.decode()); self.sock.sendall(data + b"\r\n")
  async def read(self, timeout=None):            # runs on the driver's reader thread, so blocking is fine
    while b"\r\n" not in self.buf:
      try: d = self.sock.recv(65536)
      except socket.timeout: raise TimeoutError("nothing yet")
      if not d: raise ConnectionError("mock closed the connection")
      self.buf += d
    line, self.buf = self.buf.split(b"\r\n", 1); self.log.append("<" + line.decode()); return line
