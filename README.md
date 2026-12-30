# ComponentDNA

### ESP32-Based Electronic Component Screening & Digital Inventory Management System

<p align="center">
  <strong>Bringing electronic component testing, measurement records and digital traceability into one platform.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Platform-ESP32-E7352C?style=for-the-badge&logo=espressif&logoColor=white" alt="ESP32"/>
  <img src="https://img.shields.io/badge/Backend-Python%20%7C%20Flask-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python Flask"/>
  <img src="https://img.shields.io/badge/Database-SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite"/>
  <img src="https://img.shields.io/badge/Interface-Web%20Dashboard-4285F4?style=for-the-badge&logo=googlechrome&logoColor=white" alt="Web Dashboard"/>
</p>

---

## Overview

**ComponentDNA** is an ESP32-based electronic component screening and digital inventory management project designed to bring component measurements, identification and test-history management together in a single platform.

Traditional component testing and record keeping can involve separate instruments, manual observations and disconnected spreadsheets. ComponentDNA explores a more integrated approach by combining an embedded measurement interface with a web-based dashboard and a local database.

The system connects:

- **ESP32:** Embedded hardware interface for component measurement and serial communication.
- **Web Dashboard:** Browser-based interface for component records, test workflows and measurement history.
- **Flask Backend:** Handles application logic and REST API communication.
- **SQLite Database:** Stores component information and test records.

The objective is to make preliminary component screening and test-record management more organized, accessible and traceable.

## Project Highlights

| Feature | Description |
|---|---|
| Component identification | Unique IDs for component records |
| Measurement workflows | Resistor, diode and capacitor screening |
| Digital dashboard | Centralized component and test-history view |
| Embedded integration | ESP32 serial measurement communication |
| Backend | Python Flask REST API |
| Data storage | SQLite database |
| Data management | CSV/JSON import and export |
| Serial connectivity | Browser Web Serial and optional Python bridge |

## Hardware Prototype

The project was developed around an ESP32 development board and a breadboard-based electronic testing setup.

### Prototype Gallery

**ESP32 and electronic component testing setup**

![ComponentDNA Hardware Prototype 1](assets/hardware/WhatsApp%20Image%202026-12-30%20at%2011.42.08%20PM.jpeg)

**Hardware testing arrangement**

![ComponentDNA Hardware Prototype 2](assets/hardware/WhatsApp%20Image%202026-12-30%20at%2011.42.10%20PM.jpeg)

*Photographs document the prototype setup. They should not be interpreted as proof of calibrated measurement accuracy.*

## System Architecture

ComponentDNA uses a layered architecture to connect the embedded hardware, application interface and data storage.

```mermaid
flowchart TD
    A[Electronic Component] --> B[ESP32 Measurement Interface]
    B --> C[Serial Communication]
    C --> D[Web Dashboard / Python Serial Bridge]
    D --> E[Flask REST API]
    E --> F[SQLite Database]
    F --> G[Component Records]
    F --> H[Test History]
    E --> I[Dashboard Updates]
```

### How It Works

1. A component is selected for preliminary screening.
2. The ESP32-based measurement interface handles the configured measurement process.
3. Measurement information is communicated through serial data.
4. The web application receives and processes the information.
5. The Flask backend handles application requests and database operations.
6. Component details and test records are stored in SQLite.
7. The dashboard presents the available component information and test history.

## Technology Stack

| Layer | Technologies |
|---|---|
| Embedded hardware | ESP32 |
| Firmware | Embedded C/C++, Arduino-compatible firmware, PlatformIO |
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, Flask |
| Database | SQLite |
| Communication | Serial, Web Serial API |
| Optional integration | Python, PySerial |
| Development environment | Visual Studio Code |

## Repository Structure

```text
ComponentDNA/
│
├── backend/
│   ├── __init__.py
│   ├── app.py
│   └── database.py
│
├── database/
│   └── README.txt
│
├── docs/
│   └── CircuitX26-Participation-Certificate-B-S-Ashvind.pdf
│
├── assets/
│   └── hardware/
│       ├── WhatsApp Image 2026-12-30 at 11.42.08 PM.jpeg
│       └── WhatsApp Image 2026-12-30 at 11.42.10 PM.jpeg
│
├── esp32/
│   └── componentdna/
│       ├── platformio.ini
│       └── src/
│           └── main.cpp
│
├── .gitignore
├── componentdna.ino
├── index.html
├── requirements.txt
├── requirements-serial.txt
├── run.bat
└── serial_reader.py
```

## Getting Started

### Prerequisites

Before running the project, ensure you have:

- Windows 10 or Windows 11.
- Python 3.10 or newer.
- Visual Studio Code (recommended).
- Google Chrome or Microsoft Edge for Web Serial functionality.
- ESP32 development board for hardware integration.
- PlatformIO extension or Arduino IDE for firmware development.

### 1. Clone the Repository

```bash
git clone https://github.com/Ashvind-BS/ComponentDNA.git
```

Navigate into the project directory:

```bash
cd ComponentDNA
```

### 2. Start the Application

For Windows, run:

```bash
run.bat
```

The startup script creates a Python virtual environment if required, installs the Flask dependencies and starts the backend application.

Once the server is running, open:

```text
http://127.0.0.1:5000
```

Keep the terminal open while using the application.

To stop the server, press `Ctrl + C`.

**Important:** Do not open `index.html` directly in the browser. Run the Flask application so that the frontend can communicate with the backend API.

### 3. Manual Installation

If you prefer to start the backend manually:

```bash
py -3 -m venv .venv
```

Activate the virtual environment in PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Start the backend:

```bash
python -m backend.app
```

## ESP32 Firmware Setup

The PlatformIO firmware project is available at:

```text
esp32/componentdna/
```

1. Open the directory in Visual Studio Code.
2. Install the PlatformIO IDE extension.
3. Select the appropriate ESP32 development board.
4. Connect the ESP32 through USB.
5. Build and upload the firmware.
6. Use the configured serial communication speed of **115200 baud**.

A standalone Arduino IDE sketch is also included:

```text
componentdna.ino
```

Avoid running the browser serial connection and Python serial bridge simultaneously on the same COM port.

## Optional Python Serial Bridge

The project includes an optional Python serial bridge for communicating with the ESP32.

Install the additional dependency:

```bash
python -m pip install -r requirements-serial.txt
```

Run the serial reader:

```bash
python serial_reader.py --port COM7 --type Resistor
```

Replace `COM7` with the actual ESP32 port shown in Windows Device Manager.

Supported component types:

- Resistor
- Diode
- Capacitor

## Backend API

The Flask backend exposes REST API endpoints for application communication.

| Endpoint | Purpose |
|---|---|
| `/api/health` | Check backend availability |
| `/api/records` | Access component and test records |
| `/api/dashboard` | Retrieve dashboard information |
| `/api/hardware/measurement` | Hardware measurement submission route, where supported by the backend |

Example local API checks:

```text
http://127.0.0.1:5000/api/health
http://127.0.0.1:5000/api/records
http://127.0.0.1:5000/api/dashboard
```

## Measurement Limitations & Safety

ComponentDNA is an educational prototype for preliminary electronic component screening. Its results must not be treated as certified component qualification.

The following limitations are important:

- **Resistors:** The firmware uses a configured 15 kΩ reference assumption. Verify the actual circuit and calibration before interpreting measurements.
- **Capacitors:** The configured reference is 10 µF. Capacitance is measured, but equivalent series resistance (ESR) is not measured.
- **Diodes:** Forward voltage is measured, but reverse-blocking behaviour is not tested.
- **Calibration:** Measurement accuracy depends on the actual circuit, component tolerances, reference values, wiring and calibration.
- **Hardware validation:** Software compilation and successful data communication do not independently establish measurement accuracy.

Capacitor results should receive further review using an appropriate LCR meter. Diode results are preliminary forward-voltage screening only.

Use suitable current-limited, low-voltage test supplies and protective measures. Never connect this prototype directly to mains voltage or other hazardous electrical sources.

## Database & Data Management

ComponentDNA uses SQLite for local data persistence.

The database is automatically initialized when the backend starts:

```text
database/componentdna.db
```

The database stores component information and test-history records.

Local database files and backups are excluded from Git to avoid publishing personal or demonstration data. Each local installation creates its own database.

## Hackathon Participation

ComponentDNA's project idea was presented during the **CircuitX 16-Hour Hackathon Grand Finale**, held on **19–20 December 2026** at BMSITM.

The event was organized by IEEE CASS, BMSITM and IEEE PES, BMSITM.

**Recognition:** Certificate of Participation.

[View Participation Certificate (PDF)](docs/CircuitX26-Participation-Certificate-B-S-Ashvind.pdf)

## Future Development

Potential improvements and extensions include:

- Improved measurement calibration and reference validation.
- Additional component-testing capabilities.
- More robust hardware protection and test-fixture design.
- Enhanced measurement visualization and reporting.
- Improved hardware-to-dashboard integration.
- Expanded component traceability and test analytics.

## Project Scope

ComponentDNA demonstrates an integrated approach to embedded measurement, web application development and digital component-record management.

It is intended as an educational engineering prototype and a foundation for further development. It is not a calibrated commercial tester, safety certification instrument or substitute for professional electronic component qualification equipment.

## Author

**Ashvind B. S.**

Electrical & Electronics Engineering  
BMS Institute of Technology and Management, Bengaluru

- GitHub: [@Ashvind-BS](https://github.com/Ashvind-BS)
- LinkedIn: [Ashvind B. S.](https://www.linkedin.com/in/ashvind2006/)

---

<p align="center">
  <strong>ComponentDNA — Measure. Identify. Record. Track.</strong>
</p>

<p align="center">
  If you find this project interesting, consider giving the repository a ⭐
</p>