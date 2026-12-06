"""SQLite storage layer for wrench-ledger.

Single database file, schema versioned via a migrations table. Money is
integer cents; timestamps are ISO-8601 strings. No network, no CLI/TUI
imports: the CLI and TUI are thin layers over this store and core.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path

from . import core

SCHEMA_VERSION = 1

DEFAULT_DB_PATH = Path.home() / ".local" / "share" / "wrench-ledger" / "ledger.db"


def default_db_path() -> Path:
    override = os.environ.get("WRENCH_LEDGER_DB")
    if override:
        return Path(override)
    return DEFAULT_DB_PATH


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


SCHEMA_V1 = """
CREATE TABLE IF NOT EXISTS migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS services (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    price_cents INTEGER NOT NULL,
    tax_class TEXT NOT NULL CHECK (tax_class IN ('labor','parts','travel')),
    duration_min INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS tax_rates (
    city TEXT PRIMARY KEY,
    rate_thousandths_pct INTEGER NOT NULL,
    note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    address TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL CHECK (kind IN ('quote','invoice')),
    number TEXT NOT NULL DEFAULT '',
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    job_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'quote' CHECK (status IN ('quote','booked','done','paid')),
    payment_method TEXT NOT NULL DEFAULT '' CHECK (payment_method IN ('','cash','square','other')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS line_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    description TEXT NOT NULL,
    tax_class TEXT NOT NULL CHECK (tax_class IN ('labor','parts','travel')),
    unit_cents INTEGER NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS time_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    minutes INTEGER NOT NULL CHECK (minutes > 0),
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_jobs_date ON jobs(job_date);
CREATE INDEX IF NOT EXISTS idx_line_items_job ON line_items(job_id);
CREATE INDEX IF NOT EXISTS idx_time_logs_job ON time_logs(job_id);
"""


class LedgerStore:
    def __init__(self, path: Path | str | None = None):
        self.path = Path(path) if path else default_db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.migrate()

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "LedgerStore":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def migrate(self) -> None:
        self.conn.executescript(SCHEMA_V1)
        row = self.conn.execute(
            "SELECT MAX(version) AS v FROM migrations"
        ).fetchone()
        applied = row["v"] or 0
        if applied < SCHEMA_VERSION:
            self.conn.execute(
                "INSERT INTO migrations (version, applied_at) VALUES (?, ?)",
                (SCHEMA_VERSION, utcnow()),
            )
        self.seed_defaults()
        self.conn.commit()

    def seed_defaults(self) -> None:
        cur = self.conn.execute("SELECT COUNT(*) AS c FROM services").fetchone()
        if cur["c"] == 0:
            self.conn.executemany(
                "INSERT INTO services (name, price_cents, tax_class, duration_min) VALUES (?, ?, ?, ?)",
                core.DEFAULT_MENU,
            )
        cur = self.conn.execute("SELECT COUNT(*) AS c FROM tax_rates").fetchone()
        if cur["c"] == 0:
            self.conn.executemany(
                "INSERT INTO tax_rates (city, rate_thousandths_pct, note) VALUES (?, ?, ?)",
                core.DEFAULT_TAX_RATES,
            )
        self.conn.commit()

    # ---- tax rates ----

    def tax_rates(self) -> dict[str, int]:
        rows = self.conn.execute("SELECT city, rate_thousandths_pct FROM tax_rates").fetchall()
        return {r["city"]: r["rate_thousandths_pct"] for r in rows}

    def tax_rate_notes(self) -> dict[str, str]:
        rows = self.conn.execute("SELECT city, note FROM tax_rates").fetchall()
        return {r["city"]: r["note"] for r in rows}

    def rate_for_city(self, city: str) -> int:
        return core.tax_rate_for_city(city, self.tax_rates())

    def set_tax_rate(self, city: str, rate_thousandths_pct: int, note: str = "") -> None:
        self.conn.execute(
            "INSERT INTO tax_rates (city, rate_thousandths_pct, note) VALUES (?, ?, ?) "
            "ON CONFLICT(city) DO UPDATE SET rate_thousandths_pct=excluded.rate_thousandths_pct, note=excluded.note",
            (city, rate_thousandths_pct, note),
        )
        self.conn.commit()

    # ---- services ----

    def list_services(self) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM services ORDER BY name").fetchall()
        return [dict(r) for r in rows]

    def add_service(self, name: str, price_cents: int, tax_class: str, duration_min: int = 0) -> dict:
        if tax_class not in core.TAX_CLASSES:
            raise ValueError(f"tax class must be one of {core.TAX_CLASSES}")
        cur = self.conn.execute(
            "INSERT INTO services (name, price_cents, tax_class, duration_min) VALUES (?, ?, ?, ?)",
            (name, price_cents, tax_class, duration_min),
        )
        self.conn.commit()
        return self.get_service(cur.lastrowid)

    def get_service(self, service_id: int) -> dict:
        row = self.conn.execute("SELECT * FROM services WHERE id = ?", (service_id,)).fetchone()
        if row is None:
            raise KeyError(f"no service with id {service_id}")
        return dict(row)

    def edit_service(self, service_id: int, name=None, price_cents=None, tax_class=None, duration_min=None) -> dict:
        current = self.get_service(service_id)
        if tax_class is not None and tax_class not in core.TAX_CLASSES:
            raise ValueError(f"tax class must be one of {core.TAX_CLASSES}")
        self.conn.execute(
            "UPDATE services SET name=?, price_cents=?, tax_class=?, duration_min=? WHERE id=?",
            (
                name if name is not None else current["name"],
                price_cents if price_cents is not None else current["price_cents"],
                tax_class if tax_class is not None else current["tax_class"],
                duration_min if duration_min is not None else current["duration_min"],
                service_id,
            ),
        )
        self.conn.commit()
        return self.get_service(service_id)

    def remove_service(self, service_id: int) -> None:
        self.conn.execute("DELETE FROM services WHERE id = ?", (service_id,))
        self.conn.commit()

    # ---- customers ----

    def add_customer(self, name: str, phone: str = "", address: str = "", city: str = "", notes: str = "") -> dict:
        cur = self.conn.execute(
            "INSERT INTO customers (name, phone, address, city, notes) VALUES (?, ?, ?, ?, ?)",
            (name, phone, address, city, notes),
        )
        self.conn.commit()
        return self.get_customer(cur.lastrowid)

    def list_customers(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM customers ORDER BY name").fetchall()]

    def get_customer(self, customer_id: int) -> dict:
        row = self.conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
        if row is None:
            raise KeyError(f"no customer with id {customer_id}")
        return dict(row)

    # ---- jobs (quotes and invoices) ----

    def create_job(
        self,
        kind: str,
        customer_id: int,
        job_date: str,
        lines: list[core.LineItem],
        status: str | None = None,
        number: str = "",
    ) -> dict:
        if kind not in ("quote", "invoice"):
            raise ValueError("kind must be 'quote' or 'invoice'")
        if kind == "quote":
            status = "quote"
            number = number or f"Q-{self._next_quote_seq()}"
        else:
            status = status or "booked"
            number = number or self.next_invoice_number(date.fromisoformat(job_date).year)
        now = utcnow()
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO jobs (kind, number, customer_id, job_date, status, payment_method, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, '', ?, ?)",
                (kind, number, customer_id, job_date, status, now, now),
            )
            job_id = cur.lastrowid
            for line in lines:
                self.conn.execute(
                    "INSERT INTO line_items (job_id, description, tax_class, unit_cents, quantity) VALUES (?, ?, ?, ?, ?)",
                    (job_id, line.description, line.tax_class, line.unit_cents, line.quantity),
                )
        return self.get_job(job_id)

    def _next_quote_seq(self) -> int:
        row = self.conn.execute(
            "SELECT COUNT(*) AS c FROM jobs WHERE kind='quote'"
        ).fetchone()
        return row["c"] + 1

    def next_invoice_number(self, year: int) -> str:
        rows = self.conn.execute(
            "SELECT number FROM jobs WHERE kind='invoice'"
        ).fetchall()
        seq = core.next_invoice_sequence([r["number"] for r in rows], year)
        return core.invoice_number(year, seq)

    def list_jobs(self, kind: str | None = None) -> list[dict]:
        if kind:
            rows = self.conn.execute("SELECT * FROM jobs WHERE kind=? ORDER BY job_date DESC, id DESC", (kind,)).fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM jobs ORDER BY job_date DESC, id DESC").fetchall()
        return [dict(r) for r in rows]

    def get_job(self, job_id: int) -> dict:
        row = self.conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            raise KeyError(f"no job with id {job_id}")
        job = dict(row)
        job["lines"] = [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM line_items WHERE job_id=? ORDER BY id", (job_id,)
            ).fetchall()
        ]
        job["time_logs"] = [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM time_logs WHERE job_id=? ORDER BY id", (job_id,)
            ).fetchall()
        ]
        job["customer"] = self.get_customer(job["customer_id"])
        job["totals"] = self.totals_for(job)
        return job

    def find_job_by_number(self, number: str) -> dict | None:
        row = self.conn.execute("SELECT id FROM jobs WHERE number = ?", (number,)).fetchone()
        if row is None:
            return None
        return self.get_job(row["id"])

    def totals_for(self, job: dict) -> core.Totals:
        lines = [
            core.LineItem(
                description=l["description"],
                tax_class=l["tax_class"],
                unit_cents=l["unit_cents"],
                quantity=l["quantity"],
            )
            for l in job["lines"]
        ]
        rate = self.rate_for_city(job["customer"].get("city", ""))
        return core.compute_totals(lines, rate)

    def convert_quote_to_invoice(self, quote_id: int) -> dict:
        job = self.get_job(quote_id)
        if job["kind"] != "quote":
            raise ValueError("only quotes can be converted to invoices")
        year = date.fromisoformat(job["job_date"]).year
        number = self.next_invoice_number(year)
        now = utcnow()
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO jobs (kind, number, customer_id, job_date, status, payment_method, created_at, updated_at) "
                "VALUES ('invoice', ?, ?, ?, 'booked', '', ?, ?)",
                (number, job["customer_id"], job["job_date"], now, now),
            )
            new_id = cur.lastrowid
            for line in job["lines"]:
                self.conn.execute(
                    "INSERT INTO line_items (job_id, description, tax_class, unit_cents, quantity) VALUES (?, ?, ?, ?, ?)",
                    (new_id, line["description"], line["tax_class"], line["unit_cents"], line["quantity"]),
                )
            self.conn.execute(
                "UPDATE jobs SET status='booked', updated_at=? WHERE id=?",
                (now, quote_id),
            )
        return self.get_job(new_id)

    def set_status(self, job_id: int, status: str) -> dict:
        if status not in core.STATUSES:
            raise ValueError(f"status must be one of {core.STATUSES}")
        self.conn.execute(
            "UPDATE jobs SET status=?, updated_at=? WHERE id=?",
            (status, utcnow(), job_id),
        )
        self.conn.commit()
        return self.get_job(job_id)

    def mark_paid(self, job_id: int, method: str) -> dict:
        if method not in core.PAYMENT_METHODS:
            raise ValueError(f"payment method must be one of {core.PAYMENT_METHODS}")
        job = self.get_job(job_id)
        if job["kind"] != "invoice":
            raise ValueError("only invoices can be marked paid")
        self.conn.execute(
            "UPDATE jobs SET status='paid', payment_method=?, updated_at=? WHERE id=?",
            (method, utcnow(), job_id),
        )
        self.conn.commit()
        return self.get_job(job_id)

    def log_time(self, job_id: int, minutes: int, note: str = "") -> dict:
        if minutes <= 0:
            raise ValueError("minutes must be positive")
        self.conn.execute(
            "INSERT INTO time_logs (job_id, minutes, note, created_at) VALUES (?, ?, ?, ?)",
            (job_id, minutes, note, utcnow()),
        )
        self.conn.commit()
        return self.get_job(job_id)

    # ---- reports ----

    def jobs_in_month(self, year_month: str) -> list[dict]:
        # Only invoices count as revenue; quotes are not yet earned.
        rows = self.conn.execute(
            "SELECT * FROM jobs WHERE kind='invoice' AND job_date LIKE ? ORDER BY job_date, id",
            (year_month + "-%",),
        ).fetchall()
        result = []
        for row in rows:
            job = self.get_job(row["id"])
            t = job["totals"]
            result.append(
                {
                    "date": job["job_date"],
                    "labor_cents": t.labor_cents,
                    "parts_cents": t.parts_cents,
                    "travel_cents": t.travel_cents,
                    "tax_cents": t.tax_cents,
                    "payment_method": job["payment_method"],
                }
            )
        return result

    def monthly_summary(self, year_month: str) -> core.MonthlySummary:
        return core.summarize_month(self.jobs_in_month(year_month), year_month)

    def hourly_report(self) -> list[core.HourlyRow]:
        """Effective hourly per service across done/paid jobs.

        Each job's logged minutes are split across its line items
        proportionally to line value, so multi-line jobs attribute time
        fairly instead of double-counting.
        """
        # attribute each job's minutes to its lines proportionally by value
        rows = self.conn.execute(
            "SELECT j.id AS job_id, li.description, li.unit_cents, li.quantity "
            "FROM jobs j JOIN line_items li ON li.job_id = j.id "
            "WHERE j.status IN ('done','paid') ORDER BY j.job_date, j.id, li.id"
        ).fetchall()
        jobs = {}
        for r in rows:
            jobs.setdefault(r["job_id"], []).append(r)
        minutes_by_job = {
            r["job_id"]: r["m"]
            for r in self.conn.execute("SELECT job_id, SUM(minutes) AS m FROM time_logs GROUP BY job_id")
        }
        per_line: list[tuple[str, int, int]] = []
        for job_id, lines in jobs.items():
            minutes = minutes_by_job.get(job_id, 0)
            if minutes <= 0:
                continue
            job_value = sum(r["unit_cents"] * r["quantity"] for r in lines)
            if job_value <= 0:
                continue
            for r in lines:
                value = r["unit_cents"] * r["quantity"]
                share = round(minutes * value / job_value)
                per_line.append((r["description"], value, share))
        return core.hourly_report(per_line)
