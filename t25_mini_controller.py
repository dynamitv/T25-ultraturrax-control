"""
IKA T 25 mini control - Python Controller
==========================================
Supports RS 232, USB (virtual COM), and Ethernet interfaces.

RS 232 / USB Serial configuration (from manual):
  - Baud rate  : 9600
  - Data bits  : 7
  - Parity     : Even
  - Stop bits  : 1
  - Flow ctrl  : None
  - Terminator : CR LF (\\r\\n)

Ethernet configuration:
  - Fixed port : 40812
  - DHCP or manual IP

Usage example:
    # Serial / USB
    with T25MiniController.from_serial("COM3") as disperser:
        disperser.start()
        disperser.set_speed(15000)
        time.sleep(30)
        disperser.stop()

    # Ethernet
    with T25MiniController.from_ethernet("192.168.1.50") as disperser:
        disperser.start()
        disperser.set_speed(10000)
"""

import socket
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Optional

try:
    import serial
    _SERIAL_AVAILABLE = True
except ImportError:
    _SERIAL_AVAILABLE = False


# ── Constants ─────────────────────────────────────────────────────────────────

SPEED_MIN = 600       # rpm
SPEED_MAX = 25000     # rpm
TEMP_MAX_DEFAULT = 125.0   # °C
MAINTENANCE_DEFAULT = 20   # hours (S 25 EC-T tool default)
ETHERNET_PORT = 40812
BAUD_RATE = 9600
TERMINATOR = b"\r\n"


# ── Response dataclasses ───────────────────────────────────────────────────────

@dataclass
class DeviceStatus:
    speed_setpoint: Optional[float]   # rpm
    speed_actual: Optional[float]     # rpm
    temperature: Optional[float]      # °C  (S 25 EC-T only)
    max_temperature: Optional[float]  # °C
    maintenance_remaining: Optional[float]  # seconds
    maintenance_set: Optional[float]        # seconds

    def __str__(self) -> str:
        lines = [
            "── T 25 mini control Status ──────────────",
            f"  Speed setpoint : {self.speed_setpoint} rpm",
            f"  Speed actual   : {self.speed_actual} rpm",
            f"  Temperature    : {self.temperature} °C",
            f"  Max temp       : {self.max_temperature} °C",
            f"  Maintenance    : {self._fmt_time(self.maintenance_remaining)} remaining"
            f" / {self._fmt_time(self.maintenance_set)} set",
            "──────────────────────────────────────────",
        ]
        return "\n".join(lines)

    @staticmethod
    def _fmt_time(seconds: Optional[float]) -> str:
        if seconds is None:
            return "N/A"
        h = int(seconds) // 3600
        m = (int(seconds) % 3600) // 60
        return f"{h}h {m:02d}m"


# ── Transport layer ────────────────────────────────────────────────────────────

class _SerialTransport:
    def __init__(self, port: str, timeout: float = 2.0):
        if not _SERIAL_AVAILABLE:
            raise ImportError(
                "pyserial is required for serial/USB communication.\n"
                "Install it with:  pip install pyserial"
            )
        self._port = port
        self._timeout = timeout
        self._conn = None

    def open(self):
        import serial as _serial
        self._conn = _serial.Serial(
            port=self._port,
            baudrate=BAUD_RATE,
            bytesize=_serial.SEVENBITS,
            parity=_serial.PARITY_EVEN,
            stopbits=_serial.STOPBITS_ONE,
            timeout=self._timeout,
        )

    def close(self):
        if self._conn and self._conn.is_open:
            self._conn.close()

    def send(self, command: str) -> str:
        self._conn.reset_input_buffer()
        self._conn.write((command + "\r\n").encode("ascii"))
        response = self._conn.readline()
        return response.decode("ascii", errors="replace").strip()


class _EthernetTransport:
    def __init__(self, host: str, port: int = ETHERNET_PORT, timeout: float = 2.0):
        self._host = host
        self._port = port
        self._timeout = timeout
        self._sock = None

    def open(self):
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.settimeout(self._timeout)
        self._sock.connect((self._host, self._port))

    def close(self):
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass

    def send(self, command: str) -> str:
        self._sock.sendall((command + "\r\n").encode("ascii"))
        data = b""
        while not data.endswith(b"\n"):
            chunk = self._sock.recv(256)
            if not chunk:
                break
            data += chunk
        return data.decode("ascii", errors="replace").strip()


# ── Main controller class ──────────────────────────────────────────────────────

class T25MiniController:
    """
    High-level controller for the IKA T 25 mini control disperser.

    Instantiate via the factory methods:
        T25MiniController.from_serial(port)
        T25MiniController.from_ethernet(host)
    """

    def __init__(self, transport):
        self._t = transport
        self._connected = False

    # ── Factory methods ────────────────────────────────────────────────────────

    @classmethod
    def from_serial(cls, port: str, timeout: float = 2.0) -> "T25MiniController":
        """Create controller over RS 232 or USB virtual COM port.

        Args:
            port: Serial port, e.g. 'COM3' (Windows) or '/dev/ttyUSB0' (Linux).
            timeout: Read timeout in seconds.
        """
        return cls(_SerialTransport(port, timeout))

    @classmethod
    def from_ethernet(
        cls, host: str, port: int = ETHERNET_PORT, timeout: float = 2.0
    ) -> "T25MiniController":
        """Create controller over Ethernet TCP.

        Args:
            host: IP address or hostname of the disperser.
            port: TCP port (default 40812 as per manual).
            timeout: Socket timeout in seconds.
        """
        return cls(_EthernetTransport(host, port, timeout))

    # ── Context manager ────────────────────────────────────────────────────────

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *_):
        self.disconnect()

    # ── Connection ─────────────────────────────────────────────────────────────

    def connect(self):
        """Open the communication channel."""
        self._t.open()
        self._connected = True

    def disconnect(self):
        """Close the communication channel, stopping the motor first."""
        if self._connected:
            try:
                self.stop()
            except Exception:
                pass
            self._t.close()
            self._connected = False

    # ── Low-level command ──────────────────────────────────────────────────────

    def _cmd(self, command: str) -> str:
        """Send a raw NAMUR command and return the response string."""
        response = self._t.send(command)
        return response

    def _cmd_float(self, command: str) -> Optional[float]:
        """Send a command and parse the response as float."""
        raw = self._cmd(command)
        try:
            return float(raw)
        except (ValueError, TypeError):
            return None

    # ── Device information ─────────────────────────────────────────────────────

    def get_name(self) -> str:
        """Read the device name."""
        return self._cmd("IN_NAME")

    def get_software_version(self) -> str:
        """Read software ID and version string."""
        return self._cmd("IN_SOFTWARE")

    def reset(self):
        """Switch device to normal operation mode."""
        self._cmd("RESET")

    # ── Motor control ──────────────────────────────────────────────────────────

    def start(self):
        """Start the disperser motor at the currently set speed."""
        self._cmd("START_4")

    def stop(self):
        """Stop the disperser motor."""
        self._cmd("STOP_4")

    def set_speed(self, rpm: int):
        """Set the target speed.

        Args:
            rpm: Target speed in rpm. Must be between 600 and 25000.

        Raises:
            ValueError: If rpm is outside the permitted range.
        """
        if not (SPEED_MIN <= rpm <= SPEED_MAX):
            raise ValueError(
                f"Speed {rpm} rpm is out of range [{SPEED_MIN}, {SPEED_MAX}]."
            )
        self._cmd(f"OUT_SP_4 {int(rpm)}")

    def get_speed_setpoint(self) -> Optional[float]:
        """Read the currently set (target) speed in rpm."""
        return self._cmd_float("IN_SP_4")

    def get_speed_actual(self) -> Optional[float]:
        """Read the actual current motor speed in rpm."""
        return self._cmd_float("IN_PV_4")

    # ── Temperature (S 25 EC-T tool only) ─────────────────────────────────────

    def get_temperature(self) -> Optional[float]:
        """Read the external medium temperature in °C (S 25 EC-T tool only)."""
        return self._cmd_float("IN_PV_3")

    def get_max_temperature(self) -> Optional[float]:
        """Read the set maximum temperature limit in °C."""
        return self._cmd_float("IN_SP_9")

    def set_max_temperature(self, temp_c: float):
        """Set the maximum allowed medium temperature.

        Args:
            temp_c: Maximum temperature in °C (0–125).

        Raises:
            ValueError: If temp_c is outside the valid range.
        """
        if not (0 <= temp_c <= 125):
            raise ValueError(f"Temperature {temp_c} °C must be between 0 and 125.")
        self._cmd(f"OUT_SP_9 {temp_c:.1f}")

    # ── Maintenance ────────────────────────────────────────────────────────────

    def get_maintenance_remaining(self) -> Optional[float]:
        """Read remaining maintenance time in seconds."""
        return self._cmd_float("IN_PV_20")

    def get_maintenance_set(self) -> Optional[float]:
        """Read the configured maintenance interval in seconds."""
        return self._cmd_float("IN_PV_30")

    def set_maintenance_time(self, hours: float):
        """Set the maintenance interval.

        Args:
            hours: Maintenance interval in hours (4–40 h).

        Raises:
            ValueError: If hours is outside the valid range.
        """
        seconds = int(hours * 3600)
        if not (14400 <= seconds <= 144000):
            raise ValueError(f"Maintenance time {hours} h must be between 4 and 40 hours.")
        self._cmd(f"OUT_SP_30 {seconds}")

    # ── Composite helpers ──────────────────────────────────────────────────────

    def get_status(self) -> DeviceStatus:
        """Read a full status snapshot from the device."""
        return DeviceStatus(
            speed_setpoint=self.get_speed_setpoint(),
            speed_actual=self.get_speed_actual(),
            temperature=self.get_temperature(),
            max_temperature=self.get_max_temperature(),
            maintenance_remaining=self.get_maintenance_remaining(),
            maintenance_set=self.get_maintenance_set(),
        )

    def ramp_speed(
        self,
        target_rpm: int,
        step: int = 500,
        step_delay: float = 1.0,
    ):
        """Gradually ramp speed to a target value.

        Args:
            target_rpm: Final speed in rpm.
            step: RPM increment/decrement per step (default 500).
            step_delay: Seconds to wait between steps (default 1.0).
        """
        current = self.get_speed_setpoint() or SPEED_MIN
        current = int(current)
        target_rpm = max(SPEED_MIN, min(SPEED_MAX, target_rpm))

        direction = 1 if target_rpm > current else -1
        step = abs(step) * direction

        while (direction == 1 and current < target_rpm) or (
            direction == -1 and current > target_rpm
        ):
            current = min(target_rpm, current + step) if direction == 1 else max(
                target_rpm, current + step
            )
            self.set_speed(current)
            time.sleep(step_delay)

    def run_timed(self, rpm: int, duration_s: float, ramp: bool = False):
        """Run the disperser for a fixed duration, then stop.

        Args:
            rpm: Operating speed in rpm.
            duration_s: Run time in seconds.
            ramp: If True, ramp up and down instead of stepping directly.
        """
        if ramp:
            self.start()
            self.ramp_speed(rpm)
        else:
            self.set_speed(rpm)
            self.start()

        time.sleep(duration_s)

        if ramp:
            self.ramp_speed(SPEED_MIN)
        self.stop()


# ── CLI demo ───────────────────────────────────────────────────────────────────

def _demo_serial(port: str):
    print(f"Connecting to T 25 mini control on {port} ...")
    with T25MiniController.from_serial(port) as d:
        print(f"Device: {d.get_name()}")
        print(f"Software: {d.get_software_version()}")
        print("\nInitial status:")
        print(d.get_status())

        print("\nSetting speed to 8000 rpm and running for 5 s ...")
        d.run_timed(rpm=8000, duration_s=5)
        print("Done.")


def _demo_ethernet(host: str):
    print(f"Connecting to T 25 mini control at {host}:{ETHERNET_PORT} ...")
    with T25MiniController.from_ethernet(host) as d:
        print(f"Device: {d.get_name()}")
        print(f"Software: {d.get_software_version()}")
        print("\nInitial status:")
        print(d.get_status())

        print("\nRamping to 12000 rpm, holding 10 s, then ramping down ...")
        d.start()
        d.ramp_speed(12000, step=1000, step_delay=0.5)
        time.sleep(10)
        d.ramp_speed(SPEED_MIN, step=1000, step_delay=0.5)
        d.stop()
        print("Done.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="IKA T 25 mini control – Python controller demo"
    )
    subparsers = parser.add_subparsers(dest="mode", required=True)

    sp_serial = subparsers.add_parser("serial", help="Connect via RS 232 / USB")
    sp_serial.add_argument("port", help="Serial port, e.g. COM3 or /dev/ttyUSB0")

    sp_eth = subparsers.add_parser("ethernet", help="Connect via Ethernet")
    sp_eth.add_argument("host", help="IP address of the disperser")

    args = parser.parse_args()

    if args.mode == "serial":
        _demo_serial(args.port)
    else:
        _demo_ethernet(args.host)
