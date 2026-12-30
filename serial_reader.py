"""Optional desktop serial bridge: ESP32 -> Flask API -> SQLite.

Run after starting ComponentDNA:
    python serial_reader.py --port COM7 --type Resistor
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request

try:
    import serial
except ImportError:
    print("pyserial is missing. Install it with: python -m pip install -r requirements-serial.txt")
    raise SystemExit(1)

TYPE_CONFIG = {
    "Resistor": ("resistance_ohm", "nominal_resistance_ohm", 15000.0, 5.0),
    "Capacitor": ("capacitance_uF", "nominal_capacitance_uF", 10.0, 20.0),
    "Diode": ("diode_forward_voltage_V", None, None, None),
}


def post_measurement(base_url: str, payload: dict) -> None:
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/hardware/measurement",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            result = json.loads(response.read().decode("utf-8"))
            print(f"Saved {result['component_id']} | {result['status']} | {result['reason']}")
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")
        print(f"Backend rejected measurement ({error.code}): {body}")
    except Exception as error:
        print(f"Backend connection failed: {error}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Read ComponentDNA packets from ESP32 serial.")
    parser.add_argument("--port", default="COM7", help="Serial port, e.g. COM7")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--type", choices=tuple(TYPE_CONFIG), help="Component channel to save")
    parser.add_argument("--url", default="http://127.0.0.1:5000", help="ComponentDNA backend URL")
    args = parser.parse_args()

    selected_type = args.type
    if not selected_type:
        print("Which component are you testing?")
        print("1. Resistor  2. Diode  3. Capacitor")
        choice = input("Enter 1, 2, or 3: ").strip()
        selected_type = {"1": "Resistor", "2": "Diode", "3": "Capacitor"}.get(choice)
        if not selected_type:
            print("Invalid choice.")
            return 2

    value_key, nominal_key, default_nominal, tolerance = TYPE_CONFIG[selected_type]
    print("ComponentDNA serial reader")
    print(f"Port: {args.port} | Baud: {args.baud} | Saving channel: {selected_type}")
    print("Close the browser's ESP32 connection before running this tool (one serial port at a time).")

    try:
        with serial.Serial(args.port, args.baud, timeout=1) as esp32:
            time.sleep(1.5)
            print("Connected. Press the ESP32 test button; Ctrl+C to stop.")
            while True:
                raw = esp32.readline().decode("utf-8", errors="ignore").strip()
                if not raw:
                    continue
                packet = raw.removeprefix("CDNA:").strip()
                if not packet.startswith("{"):
                    print(raw)
                    continue
                try:
                    data = json.loads(packet)
                except json.JSONDecodeError:
                    print(f"Ignored malformed packet: {raw}")
                    continue

                try:
                    measurement = float(data.get(value_key))
                except (TypeError, ValueError):
                    print(f"No {selected_type} value in packet.")
                    continue
                if measurement < 0:
                    print(f"{selected_type} measurement failed on the ESP32 (-1). Not saved.")
                    continue

                payload = {
                    "type": selected_type,
                    "measurement": measurement,
                    "label": f"ESP32 {selected_type} test",
                    "source": "ESP32 Hardware",
                    "notes": "Captured through serial_reader.py",
                }
                if nominal_key:
                    payload["nominal"] = data.get(nominal_key, default_nominal)
                    payload["tolerance"] = tolerance
                if selected_type == "Diode":
                    payload["family"] = "Silicon"
                    payload["reverse_status"] = "Untested"
                post_measurement(args.url, payload)
    except serial.SerialException as error:
        print(f"Serial connection error: {error}")
        print("Check the COM port in Device Manager and close Arduino Serial Monitor/other serial apps.")
        return 1
    except KeyboardInterrupt:
        print("\nSerial reader stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
