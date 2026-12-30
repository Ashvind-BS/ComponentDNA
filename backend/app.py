"""ComponentDNA Flask backend and same-origin frontend server."""

from __future__ import annotations

import json
import threading
import webbrowser
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from .database import (
    DB_PATH,
    SUPPORTED_TYPES,
    fetch_frontend_records,
    merge_frontend_records,
    delete_frontend_record,
    get_connection,
    initialize_database,
    replace_frontend_records,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
app = Flask(__name__)
app.json.ensure_ascii = False

initialize_database()


def _finite_number(value, field_name: str, *, allow_zero: bool = True) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name} must be a number.")
    if number != number or number in (float("inf"), float("-inf")):
        raise ValueError(f"{field_name} must be a finite number.")
    if not allow_zero and number <= 0:
        raise ValueError(f"{field_name} must be greater than zero.")
    if allow_zero and number < 0:
        raise ValueError(f"{field_name} cannot be negative.")
    return number


def _fmt_ohm(value: float) -> str:
    if value >= 1e6:
        return f"{value / 1e6:.2f} MΩ"
    if value >= 1e3:
        return f"{value / 1e3:.2f} kΩ"
    return f"{value:.2f} Ω"


def _evaluate_hardware_reading(component_type: str, data: dict) -> dict:
    """Use the same screening thresholds as the browser health evaluator."""
    if component_type == "Resistor":
        measured = _finite_number(data.get("measurement"), "Resistance")
        nominal = _finite_number(data.get("nominal", 15000), "Nominal resistance", allow_zero=False)
        tolerance = max(0.1, _finite_number(data.get("tolerance", 5), "Tolerance"))
        delta = ((measured - nominal) / nominal) * 100
        is_open = measured >= max(nominal * 10, 1e6)
        is_short = not is_open and measured <= max(0.5, nominal * 0.05) and nominal >= 10
        is_high = not is_open and delta > tolerance * 1.5
        is_low = not is_open and not is_short and delta < -tolerance * 1.5
        is_marginal = not is_open and not is_short and abs(delta) > tolerance and abs(delta) <= tolerance * 1.5
        if is_open:
            status, reason = "Reject (Do Not Use)", f"Open circuit detected ({_fmt_ohm(measured)} vs {_fmt_ohm(nominal)})."
        elif is_short:
            status, reason = "Reject (Do Not Use)", f"Shorted or charred coating ({_fmt_ohm(measured)})."
        elif is_high:
            status, reason = "Reject (Do Not Use)", f"High-resistance drift ({delta:+.1f}% exceeds +{tolerance * 1.5:.1f}%)."
        elif is_low:
            status, reason = "Reject (Do Not Use)", f"Low-resistance drift ({delta:.1f}% is below -{tolerance * 1.5:.1f}%)."
        elif is_marginal:
            status, reason = "Review (Retest)", f"Marginal drift ({delta:+.2f}% exceeds ±{tolerance}%)."
        else:
            status, reason = "Reuse Candidate", f"ΔR% {delta:+.2f} sits inside ±{tolerance}% tolerance."
        run = {"r": measured, "nominal": nominal, "tol": tolerance}

    elif component_type == "Diode":
        measured = _finite_number(data.get("measurement"), "Forward voltage")
        family = str(data.get("family") or "Silicon")
        windows = {
            "Silicon": (0.50, 0.85),
            "Schottky": (0.15, 0.45),
            "Germanium": (0.20, 0.38),
            "LED": (1.60, 3.40),
        }
        if family not in windows:
            family = "Silicon"
        vf_min, vf_max = windows[family]
        reverse = str(data.get("reverse_status") or "Untested")
        open_at = 4.20 if vf_max > 1.5 else 1.80
        is_short = measured <= 0.12 or reverse == "Leaky"
        is_open = not is_short and measured >= open_at
        if is_short:
            status, reason = "Reject (Do Not Use)", f"Shorted or reverse-leaky diode junction (Vf {measured:.2f} V)."
        elif is_open:
            status, reason = "Reject (Do Not Use)", f"Open diode junction (Vf {measured:.2f} V)."
        elif measured > vf_max + 0.35:
            status, reason = "Reject (Do Not Use)", f"Severely high Vf drop ({measured:.2f} V)."
        elif measured < vf_min or measured > vf_max:
            status, reason = "Review (Retest)", f"Vf {measured:.2f} V is outside the {vf_min:.2f}–{vf_max:.2f} V {family} window."
        else:
            status, reason = "Reuse Candidate", f"Vf {measured:.2f} V is inside the healthy {family} window."
        run = {"vf": measured, "family": family, "vfMin": vf_min, "vfMax": vf_max, "rev": reverse}

    else:
        measured = _finite_number(data.get("measurement"), "Capacitance")
        nominal = _finite_number(data.get("nominal", 10), "Nominal capacitance", allow_zero=False)
        tolerance = max(1.0, _finite_number(data.get("tolerance", 20), "Tolerance"))
        delta = ((measured - nominal) / nominal) * 100
        untested = bool(data.get("lcr_untested", True))
        esr = None if untested else _finite_number(data.get("esr"), "ESR")
        max_esr = max(0.01, _finite_number(data.get("max_esr", 0.20), "Maximum ESR", allow_zero=False))
        is_short = measured <= 0.05 or (not untested and esr is not None and esr <= 0.005)
        is_open = measured < nominal * 0.2
        high_esr = not untested and esr is not None and esr > max_esr
        severe_esr = not untested and esr is not None and esr > max_esr * 6
        severe_cap = abs(delta) > tolerance * 1.5
        marginal_cap = not severe_cap and abs(delta) > tolerance
        if is_short:
            status, reason = "Reject (Do Not Use)", "Shorted or dielectric-breakdown capacitor."
        elif is_open:
            status, reason = "Reject (Do Not Use)", f"Open or dried electrolyte ({delta:.1f}% of nominal)."
        elif severe_cap:
            status, reason = "Reject (Do Not Use)", f"Capacitance far out of tolerance ({delta:+.1f}%)."
        elif severe_esr:
            status, reason = "Reject (Do Not Use)", f"Severe ESR fault ({esr} Ω exceeds the {max_esr} Ω limit)."
        elif high_esr:
            status, reason = "Review (Retest)", f"ESR {esr} Ω exceeds the {max_esr} Ω limit."
        elif marginal_cap:
            status, reason = "Review (Retest)", f"Marginal capacitance drift ({delta:+.1f}%)."
        elif untested or esr is None:
            status, reason = "Review (Retest)", "Capacitance is recorded, but ESR is untested (LCR check required)."
        else:
            status, reason = "Reuse Candidate", f"Capacitance ({delta:+.1f}%) and ESR {esr} Ω are within healthy limits."
        run = {"c": measured, "nominal": nominal, "tol": tolerance, "esr": esr, "maxEsr": max_esr, "lcrUntested": untested}

    timestamp = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    run.update({
        "timestamp": timestamp,
        "mode": "Hardware (ESP32)",
        "status": status,
        "reason": reason,
        "notes": str(data.get("notes") or "Received from ESP32 serial reader."),
    })
    return run


def _next_component_id(connection, component_type: str) -> str:
    prefixes = {"Resistor": "RES", "Diode": "DIO", "Capacitor": "CAP"}
    prefix = prefixes[component_type]
    rows = connection.execute(
        "SELECT component_id FROM components WHERE component_id LIKE ?",
        (f"{prefix}-%",),
    ).fetchall()
    max_number = 0
    for row in rows:
        try:
            max_number = max(max_number, int(str(row["component_id"]).split("-")[1]))
        except (ValueError, IndexError):
            continue
    return f"{prefix}-{max_number + 1:04d}"


def _insert_run(connection, component_id: str, component_type: str, run: dict) -> None:
    resistance = run.get("r") if component_type == "Resistor" else None
    capacitance = run.get("c") if component_type == "Capacitor" else None
    diode_vf = run.get("vf") if component_type == "Diode" else None
    esr = run.get("esr") if component_type == "Capacitor" else None
    connection.execute(
        """INSERT INTO test_runs (
            component_id, resistance_ohm, capacitance_uF,
            diode_forward_voltage_V, esr_ohm, status, test_source,
            raw_data, test_date
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            component_id, resistance, capacitance, diode_vf, esr,
            run["status"], run["mode"], json.dumps(run, ensure_ascii=False), run["timestamp"],
        ),
    )


def save_hardware_measurement(data: dict) -> dict:
    component_type = data.get("type")
    if component_type not in SUPPORTED_TYPES:
        raise ValueError("type must be Resistor, Diode, or Capacitor.")

    run = _evaluate_hardware_reading(component_type, data)
    component_id = str(data.get("component_id") or "").strip()
    label = str(data.get("label") or f"ESP32 {component_type} measurement")[:200]
    source = str(data.get("source") or "ESP32 Hardware")[:200]

    with get_connection() as connection:
        if component_id:
            row = connection.execute(
                "SELECT component_type FROM components WHERE component_id = ?", (component_id,)
            ).fetchone()
            if row and row["component_type"] != component_type:
                raise ValueError("The selected component ID belongs to a different component type.")
        else:
            component_id = _next_component_id(connection, component_type)

        nominal = run.get("nominal")
        tolerance = run.get("tol")
        connection.execute(
            """INSERT INTO components
               (component_id, component_type, component_name, rated_value, tolerance, source)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(component_id) DO UPDATE SET
                 component_name=excluded.component_name,
                 rated_value=excluded.rated_value,
                 tolerance=excluded.tolerance,
                 source=excluded.source""",
            (component_id, component_type, label, nominal, tolerance, source),
        )
        _insert_run(connection, component_id, component_type, run)

    return {"component_id": component_id, "status": run["status"], "reason": run["reason"], "run": run}


@app.get("/")
def home():
    return send_from_directory(PROJECT_ROOT, "index.html")


@app.get("/api/health")
def health():
    try:
        with get_connection() as connection:
            connection.execute("SELECT 1").fetchone()
        return jsonify({
            "project": "ComponentDNA",
            "status": "online",
            "database": "SQLite connected",
            "database_path": str(DB_PATH),
        })
    except Exception as error:
        return jsonify({"project": "ComponentDNA", "status": "error", "error": str(error)}), 500


@app.get("/api/records")
def get_records():
    return jsonify(fetch_frontend_records())


@app.put("/api/records")
def put_records():
    records = request.get_json(silent=True)
    if not isinstance(records, list):
        return jsonify({"error": "Send a JSON array of component records."}), 400
    try:
        # Merge instead of deleting omitted IDs: the optional Python serial bridge
        # can add a new component while the browser page is still open.
        merge_frontend_records(records)
        return jsonify({"message": "Records synchronised to SQLite.", "count": len(fetch_frontend_records())})
    except (ValueError, TypeError) as error:
        return jsonify({"error": str(error)}), 400
    except Exception as error:
        app.logger.exception("Failed to save component records")
        return jsonify({"error": f"Database save failed: {error}"}), 500


@app.post("/api/records/replace")
def replace_records_route():
    records = request.get_json(silent=True)
    if not isinstance(records, list):
        return jsonify({"error": "Send a JSON array of component records."}), 400
    try:
        replace_frontend_records(records)
        return jsonify({"message": "Component records replaced.", "count": len(fetch_frontend_records())})
    except (ValueError, TypeError) as error:
        return jsonify({"error": str(error)}), 400
    except Exception as error:
        app.logger.exception("Failed to replace component records")
        return jsonify({"error": f"Database save failed: {error}"}), 500


@app.delete("/api/records/<component_id>")
def delete_record_route(component_id: str):
    if not delete_frontend_record(component_id):
        return jsonify({"error": "Component ID was not found."}), 404
    return jsonify({"message": "Component and test history deleted.", "component_id": component_id})


@app.post("/api/hardware/measurement")
def hardware_measurement():
    data = request.get_json(silent=True) or {}
    try:
        result = save_hardware_measurement(data)
        return jsonify({"message": "Hardware measurement saved.", **result}), 201
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    except Exception as error:
        app.logger.exception("Failed to save hardware measurement")
        return jsonify({"error": f"Could not save hardware measurement: {error}"}), 500


@app.route("/api/test", methods=["GET", "POST"])
def test_compatibility():
    if request.method == "GET":
        return jsonify({"message": "Send a hardware measurement with POST /api/hardware/measurement.", "source": "API"})

    data = request.get_json(silent=True) or {}
    # Compatibility with the earlier serial_reader.py multi-channel payload.
    if data.get("type") in SUPPORTED_TYPES:
        try:
            return jsonify(save_hardware_measurement(data)), 201
        except ValueError as error:
            return jsonify({"error": str(error)}), 400

    field_map = [
        ("Resistor", "resistance_ohm", "nominal_resistance_ohm", 15000, 5),
        ("Capacitor", "capacitance_uF", "nominal_capacitance_uF", 10, 20),
        ("Diode", "diode_forward_voltage_V", None, None, None),
    ]
    created = []
    for component_type, field, nominal_field, default_nominal, tolerance in field_map:
        try:
            value = float(data.get(field))
        except (TypeError, ValueError):
            continue
        if value < 0:
            continue
        measurement = {"type": component_type, "measurement": value, "source": data.get("source", "ESP32")}
        if nominal_field:
            measurement["nominal"] = data.get(nominal_field, default_nominal)
            measurement["tolerance"] = tolerance
        if component_type == "Diode":
            measurement["family"] = "Silicon"
            measurement["reverse_status"] = "Untested"
        try:
            created.append(save_hardware_measurement(measurement))
        except ValueError:
            continue
    return jsonify({
        "message": "Legacy multi-channel reading processed.",
        "records_created": created,
        "count": len(created),
    }), 201


@app.get("/api/components")
def get_components():
    with get_connection() as connection:
        rows = connection.execute(
            """SELECT c.component_id, c.component_type, c.component_name,
                      c.rated_value, c.tolerance, c.source,
                      COUNT(t.run_id) AS total_tests, MAX(t.test_date) AS latest_test
               FROM components c LEFT JOIN test_runs t ON c.component_id = t.component_id
               WHERE c.component_type IN (?, ?, ?)
               GROUP BY c.component_id ORDER BY c.date_created DESC""",
            SUPPORTED_TYPES,
        ).fetchall()
    return jsonify([dict(row) for row in rows])


@app.get("/api/tests")
def get_all_tests():
    with get_connection() as connection:
        rows = connection.execute(
            """SELECT t.* FROM test_runs t
               JOIN components c ON c.component_id = t.component_id
               WHERE c.component_type IN (?, ?, ?)
               ORDER BY t.test_date DESC, t.run_id DESC""",
            SUPPORTED_TYPES,
        ).fetchall()
    return jsonify([dict(row) for row in rows])


@app.get("/api/history/<component_id>")
def get_history(component_id: str):
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM test_runs WHERE component_id = ? ORDER BY run_id ASC",
            (component_id,),
        ).fetchall()
    return jsonify([dict(row) for row in rows])


@app.get("/api/dashboard")
def dashboard():
    with get_connection() as connection:
        total_components = connection.execute(
            "SELECT COUNT(*) FROM components WHERE component_type IN (?, ?, ?)", SUPPORTED_TYPES
        ).fetchone()[0]
        total_tests = connection.execute(
            """SELECT COUNT(*) FROM test_runs t JOIN components c ON c.component_id=t.component_id
               WHERE c.component_type IN (?, ?, ?)""", SUPPORTED_TYPES
        ).fetchone()[0]
        statuses = connection.execute(
            """SELECT t.status, COUNT(*) AS count FROM test_runs t
               JOIN components c ON c.component_id=t.component_id
               WHERE c.component_type IN (?, ?, ?) GROUP BY t.status""", SUPPORTED_TYPES
        ).fetchall()
    return jsonify({
        "total_components": total_components,
        "total_tests": total_tests,
        "statuses": {row["status"]: row["count"] for row in statuses},
    })


@app.post("/api/ohmrevive")
def ohmrevive():
    data = request.get_json(silent=True) or {}
    try:
        target = _finite_number(data.get("target_ohm"), "Target resistance", allow_zero=False)
        tolerance = _finite_number(data.get("tolerance_percent", 5), "Tolerance")
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    with get_connection() as connection:
        rows = connection.execute(
            """SELECT c.component_id, c.component_type, t.resistance_ohm, t.status
               FROM components c JOIN test_runs t ON c.component_id=t.component_id
               WHERE c.component_type='Resistor'
                 AND t.run_id=(SELECT MAX(t2.run_id) FROM test_runs t2 WHERE t2.component_id=c.component_id)"""
        ).fetchall()

    reusable = [
        row for row in rows
        if row["status"] == "Reuse Candidate" and row["resistance_ohm"] is not None and row["resistance_ohm"] > 0
    ]
    results = []

    def add_result(ids, values, method, calculated):
        error_percent = abs(calculated - target) / target * 100
        if error_percent <= tolerance:
            results.append({
                "components": ids,
                "values_ohm": values,
                "method": method,
                "calculated_ohm": round(calculated, 3),
                "target_ohm": target,
                "error_percent": round(error_percent, 3),
            })

    for resistor in reusable:
        add_result([resistor["component_id"]], [resistor["resistance_ohm"]], "Single", resistor["resistance_ohm"])
    for i, first in enumerate(reusable):
        for second in reusable[i + 1:]:
            ids = [first["component_id"], second["component_id"]]
            values = [first["resistance_ohm"], second["resistance_ohm"]]
            add_result(ids, values, "Series", sum(values))
            add_result(ids, values, "Parallel", (values[0] * values[1]) / sum(values))
    results.sort(key=lambda item: item["error_percent"])
    return jsonify({
        "feature": "OhmRevive",
        "target_ohm": target,
        "tolerance_percent": tolerance,
        "available_resistors": len(reusable),
        "recommendations": results[:10],
        "message": "Suitable recovered combinations found." if results else "No suitable recovered resistor combination found.",
    })


if __name__ == "__main__":
    # Open the browser automatically when the server is started from VS Code/run.bat.
    threading.Timer(1.2, lambda: webbrowser.open("http://127.0.0.1:5000")).start()
    print("\nComponentDNA is ready at http://127.0.0.1:5000")
    print(f"SQLite database: {DB_PATH}\n")
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)
