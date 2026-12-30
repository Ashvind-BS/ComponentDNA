"""SQLite persistence for ComponentDNA.

The existing components/test_runs tables remain the single source of truth.
Each test run stores its complete UI payload in test_runs.raw_data so the
frontend can reconstruct its full history without a second database.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = PROJECT_ROOT / "database" / "componentdna.db"
DB_PATH = Path(os.environ.get("COMPONENTDNA_DB_PATH", str(DEFAULT_DB_PATH))).resolve()
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

SUPPORTED_TYPES = ("Resistor", "Diode", "Capacitor")


class ClosingConnection(sqlite3.Connection):
    """Commit/rollback as normal, then close when used in a with block."""

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH, timeout=10, factory=ClosingConnection)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


def _columns(connection: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}


def initialize_database() -> None:
    """Create the schema and safely add fields missing from older project DBs."""
    with get_connection() as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS components (
                component_id TEXT PRIMARY KEY,
                component_type TEXT NOT NULL,
                component_name TEXT,
                rated_value REAL,
                tolerance REAL,
                date_created TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS test_runs (
                run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                component_id TEXT NOT NULL,
                resistance_ohm REAL,
                capacitance_uF REAL,
                diode_forward_voltage_V REAL,
                esr_ohm REAL,
                inductance_uH REAL,
                status TEXT,
                test_source TEXT,
                raw_data TEXT,
                test_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (component_id) REFERENCES components(component_id)
                    ON DELETE CASCADE
            )"""
        )

        # Existing project databases may predate the source column.
        component_columns = _columns(connection, "components")
        if "source" not in component_columns:
            connection.execute("ALTER TABLE components ADD COLUMN source TEXT")

        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_test_runs_component_date "
            "ON test_runs(component_id, test_date)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_components_type "
            "ON components(component_type)"
        )


def _number(value):
    try:
        if value is None or value == "":
            return None
        number = float(value)
        return number if number == number and abs(number) != float("inf") else None
    except (TypeError, ValueError):
        return None


def _run_columns(component_type: str, run: dict) -> tuple:
    resistance = capacitance = diode_vf = esr = inductance = None
    if component_type == "Resistor":
        resistance = _number(run.get("r", run.get("resistance_ohm")))
    elif component_type == "Diode":
        diode_vf = _number(run.get("vf", run.get("diode_forward_voltage_V")))
    elif component_type == "Capacitor":
        capacitance = _number(run.get("c", run.get("capacitance_uF")))
        esr = _number(run.get("esr", run.get("esr_ohm")))
    return resistance, capacitance, diode_vf, esr, inductance


def replace_frontend_records(records: list[dict]) -> None:
    """Atomically synchronise all Resistor/Diode/Capacitor records to SQLite.

    Legacy/unclassified hardware rows are intentionally left untouched.
    """
    if not isinstance(records, list):
        raise ValueError("Records payload must be a JSON array.")

    normalized: list[dict] = []
    seen: set[str] = set()
    for record in records:
        if not isinstance(record, dict):
            continue
        component_id = str(record.get("id", "")).strip()
        component_type = record.get("type")
        runs = record.get("runs")
        if not component_id or component_type not in SUPPORTED_TYPES or not isinstance(runs, list) or not runs:
            continue
        if component_id in seen:
            raise ValueError(f"Duplicate component ID: {component_id}")
        seen.add(component_id)
        normalized.append(record)

    with get_connection() as connection:
        existing_rows = connection.execute(
            "SELECT component_id FROM components WHERE component_type IN (?, ?, ?)",
            SUPPORTED_TYPES,
        ).fetchall()
        existing_ids = {row["component_id"] for row in existing_rows}

        # Remove only frontend-managed components that no longer exist in the UI.
        for obsolete_id in existing_ids - seen:
            connection.execute("DELETE FROM test_runs WHERE component_id = ?", (obsolete_id,))
            connection.execute("DELETE FROM components WHERE component_id = ?", (obsolete_id,))

        for record in normalized:
            component_id = str(record["id"]).strip()
            component_type = record["type"]
            label = str(record.get("label") or f"{component_type} Sample")[:200]
            source = str(record.get("source") or "Bench Salvage")[:200]
            runs = record["runs"]
            latest = runs[-1] if runs else {}
            rated_value = _number(latest.get("nominal"))
            tolerance = _number(latest.get("tol"))

            connection.execute(
                """INSERT INTO components
                   (component_id, component_type, component_name, rated_value, tolerance, source)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(component_id) DO UPDATE SET
                     component_type=excluded.component_type,
                     component_name=excluded.component_name,
                     rated_value=excluded.rated_value,
                     tolerance=excluded.tolerance,
                     source=excluded.source""",
                (component_id, component_type, label, rated_value, tolerance, source),
            )
            connection.execute("DELETE FROM test_runs WHERE component_id = ?", (component_id,))

            for run in runs:
                if not isinstance(run, dict):
                    continue
                run_data = dict(run)
                run_data.setdefault("type", component_type)
                run_data.setdefault("label", label)
                run_data.setdefault("source", source)
                timestamp = str(run_data.get("timestamp") or "")
                status = str(run_data.get("status") or "Review (Retest)")
                mode = str(run_data.get("mode") or "Manual")
                resistance, capacitance, diode_vf, esr, inductance = _run_columns(component_type, run_data)

                import json
                connection.execute(
                    """INSERT INTO test_runs (
                        component_id, resistance_ohm, capacitance_uF,
                        diode_forward_voltage_V, esr_ohm, inductance_uH,
                        status, test_source, raw_data, test_date
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, COALESCE(NULLIF(?, ''), CURRENT_TIMESTAMP))""",
                    (
                        component_id, resistance, capacitance, diode_vf, esr, inductance,
                        status, mode, json.dumps(run_data, ensure_ascii=False), timestamp,
                    ),
                )



def merge_frontend_records(records: list[dict]) -> None:
    """Upsert browser records without deleting newer records added by the serial bridge."""
    merged = {record["id"]: record for record in fetch_frontend_records()}
    for record in records:
        if isinstance(record, dict) and record.get("id"):
            merged[str(record["id"])] = record
    replace_frontend_records(list(merged.values()))


def delete_frontend_record(component_id: str) -> bool:
    """Delete one UI-managed component and its runs."""
    with get_connection() as connection:
        row = connection.execute(
            "SELECT component_type FROM components WHERE component_id = ?", (component_id,)
        ).fetchone()
        if not row or row["component_type"] not in SUPPORTED_TYPES:
            return False
        connection.execute("DELETE FROM test_runs WHERE component_id = ?", (component_id,))
        connection.execute("DELETE FROM components WHERE component_id = ?", (component_id,))
        return True


def fetch_frontend_records() -> list[dict]:
    """Rebuild the exact record shape expected by index.html from SQLite."""
    import json

    with get_connection() as connection:
        components = connection.execute(
            """SELECT component_id, component_type, component_name, source, date_created
               FROM components
               WHERE component_type IN (?, ?, ?)
               ORDER BY date_created DESC, component_id""",
            SUPPORTED_TYPES,
        ).fetchall()
        records: list[dict] = []
        for component in components:
            rows = connection.execute(
                """SELECT status, test_source, raw_data, test_date,
                          resistance_ohm, capacitance_uF, diode_forward_voltage_V, esr_ohm
                   FROM test_runs WHERE component_id = ? ORDER BY run_id ASC""",
                (component["component_id"],),
            ).fetchall()
            runs = []
            for row in rows:
                try:
                    run = json.loads(row["raw_data"] or "{}")
                    if not isinstance(run, dict):
                        run = {}
                except (TypeError, ValueError):
                    run = {}
                run.setdefault("timestamp", row["test_date"])
                run.setdefault("status", row["status"] or "Review (Retest)")
                run.setdefault("mode", row["test_source"] or "Manual")
                # Older entries may contain only database measurement columns.
                if component["component_type"] == "Resistor":
                    run.setdefault("r", row["resistance_ohm"])
                elif component["component_type"] == "Diode":
                    run.setdefault("vf", row["diode_forward_voltage_V"])
                else:
                    run.setdefault("c", row["capacitance_uF"])
                    run.setdefault("esr", row["esr_ohm"])
                runs.append(run)

            if runs:
                records.append({
                    "id": component["component_id"],
                    "type": component["component_type"],
                    "label": component["component_name"] or f"{component['component_type']} Sample",
                    "source": component["source"] or "Bench Salvage",
                    "runs": runs,
                })

    records.sort(
        key=lambda item: item["runs"][-1].get("timestamp", ""),
        reverse=True,
    )
    return records
