# IKA T 25 mini control — Python Controller

A Python library for controlling the IKA T 25 mini control disperser over RS 232, USB, or Ethernet.

---

## Requirements

- Python 3.7+
- `pyserial` (serial/USB only)

```bash
pip install pyserial
```

No extra packages are needed for Ethernet — it uses the standard `socket` library.

---

## Connecting

### Serial / USB

Connect the disperser to your PC via USB (USB-C to USB-A cable) or RS 232. Find the port
assigned by your OS (`COM3` on Windows, `/dev/ttyUSB0` on Linux/macOS), then:

```python
from t25_mini_controller import T25MiniController

with T25MiniController.from_serial("COM3") as d:
    print(d.get_name())
```

The serial settings (9600 baud, 7 data bits, even parity, 1 stop bit) are configured
automatically as specified in the device manual.

### Ethernet

Connect the disperser and your PC to the same network (or directly via Ethernet cable).
Enable DHCP on the device or assign a static IP manually, then:

```python
with T25MiniController.from_ethernet("192.168.1.50") as d:
    print(d.get_name())
```

The TCP port is fixed at **40812** as per the device manual.

---

## Quick Start

```python
from t25_mini_controller import T25MiniController

with T25MiniController.from_serial("COM3") as d:

    # Check status before starting
    print(d.get_status())

    # Set speed and run for 60 seconds
    d.set_speed(12000)
    d.start()

    import time
    time.sleep(60)

    d.stop()
```

---

## API Reference

### Factory methods

| Method | Description |
|--------|-------------|
| `T25MiniController.from_serial(port, timeout=2.0)` | Connect via RS 232 or USB virtual COM port |
| `T25MiniController.from_ethernet(host, port=40812, timeout=2.0)` | Connect via Ethernet TCP |

Both support use as a context manager (`with` statement), which automatically
stops the motor and closes the connection on exit.

---

### Connection

| Method | Description |
|--------|-------------|
| `.connect()` | Open the communication channel |
| `.disconnect()` | Stop motor and close the channel |

---

### Device info

| Method | Returns | Description |
|--------|---------|-------------|
| `.get_name()` | `str` | Device name |
| `.get_software_version()` | `str` | Software ID and version string |
| `.reset()` | — | Switch device to normal operation mode |

---

### Motor control

Speed range: **600 – 25 000 rpm**

| Method | Returns | Description |
|--------|---------|-------------|
| `.start()` | — | Start motor at the currently set speed |
| `.stop()` | — | Stop the motor |
| `.set_speed(rpm)` | — | Set target speed in rpm |
| `.get_speed_setpoint()` | `float` | Read the configured target speed |
| `.get_speed_actual()` | `float` | Read the live motor speed |

---

### Temperature

> Requires the **S 25 EC-T** dispersing tool. Returns `None` with other tools.

| Method | Returns | Description |
|--------|---------|-------------|
| `.get_temperature()` | `float` | Read medium temperature in °C |
| `.get_max_temperature()` | `float` | Read the set maximum temperature limit |
| `.set_max_temperature(temp_c)` | — | Set the limit (0 – 125 °C). Motor stops if exceeded. |

---

### Maintenance

| Method | Returns | Description |
|--------|---------|-------------|
| `.get_maintenance_remaining()` | `float` | Remaining maintenance time in seconds |
| `.get_maintenance_set()` | `float` | Configured maintenance interval in seconds |
| `.set_maintenance_time(hours)` | — | Set the interval (4 – 40 hours) |

The default maintenance interval for the S 25 EC-T tool is 20 hours. The device
does not stop automatically when the interval expires, but the status LED blinks
orange as a reminder.

---

### Helpers

#### `get_status()` → `DeviceStatus`

Fetches a full snapshot in one call and prints cleanly:

```python
print(d.get_status())
# ── T 25 mini control Status ──────────────
#   Speed setpoint : 12000.0 rpm
#   Speed actual   : 11987.0 rpm
#   Temperature    : 23.5 °C
#   Max temp       : 125.0 °C
#   Maintenance    : 18h 30m remaining / 20h 00m set
# ──────────────────────────────────────────
```

#### `ramp_speed(target_rpm, step=500, step_delay=1.0)`

Gradually steps speed up or down to avoid splashing:

```python
d.start()
d.ramp_speed(20000, step=1000, step_delay=0.5)  # ramp up
time.sleep(30)
d.ramp_speed(600, step=1000, step_delay=0.5)    # ramp down
d.stop()
```

#### `run_timed(rpm, duration_s, ramp=False)`

Convenience wrapper that starts, waits, then stops:

```python
# Instant start/stop
d.run_timed(rpm=10000, duration_s=120)

# With gradual ramp up and down
d.run_timed(rpm=18000, duration_s=300, ramp=True)
```

---

## Technical specs (from manual)

| Parameter | Value |
|-----------|-------|
| Speed range | 600 – 25 000 rpm |
| Motor output | 160 W at 25 000 rpm |
| Max viscosity | 2 000 mPa·s |
| Volume range (H₂O) | 0.001 – 1.5 L |
| Interfaces | USB, RS 232, Ethernet, wireless |
| RS 232 baud rate | 9600, 7E1 |
| Ethernet port | 40812 (fixed) |

---

## Safety notes

- Always immerse the dispersing tool in the medium **before** starting.
- Keep at least **10 mm** between the tool and the vessel bottom.
- Never run the dispersing tool dry — it will damage the gasket and bearings.
- Pull the power plug before changing or handling the dispersing tool.
- If the motor makes unusual noises, stop immediately and inspect the tool.

---

## Warranty

The device carries a **24-month warranty** from IKA. The warranty does not cover
damage from improper use or accessories not approved by IKA.
Contact: [sales@ika.de](mailto:sales@ika.de) · [www.ika.com](https://www.ika.com)
