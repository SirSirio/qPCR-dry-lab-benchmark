"""The one place where we touch PyLabRobot: its version, and the serial line.

Call `install_serial_seam()` once, before a driver with a serial cable is created. After it, such a
driver also takes an address like "socket://127.0.0.1:5701". A real port ("COM4") works as before.
"""

import types

import pylabrobot.io.serial as plr_serial
import serial
import serial.tools.list_ports

# The version all drivers were tested with; requirements-cell.txt installs the same one.
PLR_COMMIT = "d17623222b13e44484bda24b2a2cac8581fb6c35"


def install_serial_seam() -> None:
    """Let PyLabRobot open its serial lines with pyserial's `serial_for_url`.

    Only PyLabRobot's own name `serial` is replaced. Changing `serial.Serial` for the whole program
    looks simpler, but then a COM port calls itself for ever.
    """
    plr_serial.serial = types.SimpleNamespace(
        Serial=lambda port, **kw: serial.serial_for_url(port, **kw),
        SerialException=serial.SerialException, tools=serial.tools)
