# ComponentDNA

**ESP32-based electronic component screening and digital inventory system.**

ComponentDNA combines an ESP32 measurement interface, a Flask REST API, an SQLite database and a browser dashboard to record component measurements and maintain test history.

> **Project status:** This repository contains the software and firmware prototype. Measurement accuracy and hardware safety depend on the actual test fixture, component values, calibration and wiring. Treat results as preliminary screening, not certified component qualification.

## Features

- Dashboard for component records and test history.
- Unique component IDs and repeat-test records.
- Resistor, diode and capacitor measurement workflows.
- Preliminary PASS/review/reject-style screening based on configured thresholds.
- Flask backend with SQLite persistence.
- ESP32 serial measurement packets.
- CSV/JSON data export and import features in the web interface.
- Optional Python serial bridge.

## Repository structure

```text
ComponentDNA/
├── backend/
│   ├── __init__.py
│   ├── app.py
│   └── database.py
├── database/
│   └── README.txt
├── esp32/
│   └── componentdna/
│       ├── platformio.ini
│       └── src/main.cpp
├── .gitignore
├── componentdna.ino
├── index.html
├── requirements.txt
├── requirements-serial.txt
├── run.bat
└── serial_reader.py
```

## Requirements

- Windows 10/11 (the included `run.bat` is for Windows)
- Python 3.10 or newer
- A modern Chromium-based browser such as Chrome or Edge for Web Serial
- ESP32 development board for hardware testing
- PlatformIO for building/uploading the ESP32 firmware (optional if using Arduino IDE with the standalone sketch)

## Run the web application

1. Clone or download this repository.
2. Open the repository folder in VS Code or a terminal.
3. Run `run.bat` on Windows.
4. On first launch, the script creates `.venv` and installs the Flask dependency.
5. Open `http://127.0.0.1:5000` if the browser does not open automatically.
6. Keep the terminal open while using the application. Press `Ctrl+C` to stop the server.

Do not open `index.html` directly. The Flask server must serve it so the frontend can call the `/api/...` endpoints.

### Manual startup

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m backend.app
```

## ESP32 firmware

The PlatformIO project is in `esp32/componentdna/`. Open that folder in VS Code with the PlatformIO extension, select the appropriate ESP32 Dev Module and upload the firmware. The default serial speed is **115200 baud**.

The standalone sketch `componentdna.ino` is also included for Arduino IDE use. Avoid running two serial readers against the same COM port simultaneously.

The browser's **Connect ESP32** feature uses Web Serial and requires a supported browser. Select the correct component type in the Test Bench before initiating a test.

## Optional Python serial bridge

Install the optional serial dependency:

```powershell
python -m pip install -r requirements-serial.txt
```

Then run (replace `COM7` with the ESP32 port shown in Device Manager):

```powershell
python serial_reader.py --port COM7 --type Resistor
```

Supported component types are `Resistor`, `Diode` and `Capacitor`.

## API quick checks

With the Flask server running, visit:

- `http://127.0.0.1:5000/api/health`
- `http://127.0.0.1:5000/api/records`
- `http://127.0.0.1:5000/api/dashboard`

## Measurement limitations and safety

- The current firmware uses configured reference assumptions for a **15 kΩ resistor**, a **10 µF capacitor** and a silicon-diode reference window. Update nominal values and tolerance settings to match the actual component and fixture before interpreting results.
- Capacitance is measured, but **ESR is not measured**. Capacitor results should be treated as requiring review/retest until ESR is checked using an appropriate LCR meter.
- Diode forward voltage is measured, but **reverse blocking is not tested**. The diode result is a preliminary screen, not a complete diode qualification.
- Validate the physical resistor/charge paths, component pinout, current limits and wiring before relying on readings.
- Calibrate measurements against suitable reference instruments and document the test conditions. Software compilation alone does not validate measurement accuracy.
- Use current-limited, low-voltage test supplies and appropriate protection. Do not connect the prototype directly to mains or other hazardous electrical sources.

## Database and privacy

The SQLite database is created automatically at `database/componentdna.db` on first launch. Local database files and backups are excluded from Git because they may contain personal or demonstration records. Each user starts with a fresh local database.

## Current scope

ComponentDNA is an educational prototype for component screening and inventory/test-history management. It is not a calibrated commercial tester, safety certification instrument or substitute for professional component qualification equipment.

## Contributors

Project by **Ashvind B. S.** and collaborators. Add/confirm contributor names and roles before publishing a public project announcement.
