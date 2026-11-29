"""Bounded Phase 0 experiments; no application, models, providers or customer data.

Run with Python 3.11+: python scripts/phase0_probe.py
The schematic SQLite tables are disposable probes, not production migrations.
"""

from __future__ import annotations

import hashlib
import json
import platform
import sqlite3
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path


def connect(database: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(database, timeout=5, isolation_level=None)
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


def commit_probe(
    database: Path,
    draft_id: str,
    key: str,
    payload: str,
    expected_version: int = 1,
    fail_after_invoice: bool = False,
) -> str:
    """Exercise serialized writes, replay identity and CAS on schematic tables."""
    digest = hashlib.sha256(payload.encode()).hexdigest()
    connection = connect(database)
    try:
        connection.execute("BEGIN IMMEDIATE")
        previous = connection.execute(
            "SELECT draft_id, request_digest FROM operations WHERE key=?", (key,)
        ).fetchone()
        if previous is not None:
            connection.rollback()
            return "replay" if previous == (draft_id, digest) else "key_conflict"
        changed = connection.execute(
            "UPDATE drafts SET version=version+1, state='committed' "
            "WHERE id=? AND version=? AND state='pending'",
            (draft_id, expected_version),
        ).rowcount
        if changed != 1:
            connection.rollback()
            return "version_or_state_conflict"
        connection.execute(
            "INSERT INTO operations VALUES (?, ?, ?)", (key, draft_id, digest)
        )
        connection.execute(
            "INSERT INTO invoices VALUES (?, ?, ?)", (draft_id, key, 150_000)
        )
        if fail_after_invoice:
            raise RuntimeError("intentional rollback probe")
        connection.execute(
            "INSERT INTO payments VALUES (?, ?, ?)",
            (f"{draft_id}-receipt", draft_id, 100_000),
        )
        connection.commit()
        return "committed"
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def run() -> dict:
    checks: dict[str, bool] = {}
    billed, received, incurred, paid = 150_000, 100_000, 45_000, 45_000
    financial = {
        "billed_paise": billed,
        "received_paise": received,
        "material_incurred_paise": incurred,
        "material_paid_paise": paid,
        "outstanding_paise": billed - received,
        "margin_before_other_costs_paise": billed - incurred,
        "net_cash_after_materials_paise": received - paid,
        "outstanding_after_later_payment_paise": billed - received - 50_000,
    }
    checks["integer_paise_reference_arithmetic"] = (
        financial["outstanding_paise"] == 50_000
        and financial["margin_before_other_costs_paise"] == 105_000
        and financial["net_cash_after_materials_paise"] == 55_000
        and financial["outstanding_after_later_payment_paise"] == 0
    )
    reference = date(2026, 11, 29)
    days_to_friday = (4 - reference.weekday()) % 7 or 7
    friday = reference + timedelta(days=days_to_friday)
    checks["fixed_date_next_friday"] = friday == date(2026, 12, 4)

    with tempfile.TemporaryDirectory(prefix="voiceledger-phase0-") as temporary:
        database = Path(temporary) / "probe.sqlite3"
        connection = connect(database)
        journal_mode = connection.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        connection.executescript(
            """
            CREATE TABLE drafts (
                id TEXT PRIMARY KEY,
                version INTEGER NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('pending', 'committed'))
            );
            CREATE TABLE operations (
                key TEXT PRIMARY KEY,
                draft_id TEXT NOT NULL UNIQUE REFERENCES drafts(id),
                request_digest TEXT NOT NULL
            );
            CREATE TABLE invoices (
                id TEXT PRIMARY KEY,
                operation_key TEXT NOT NULL UNIQUE REFERENCES operations(key),
                billed_paise INTEGER NOT NULL
                    CHECK(typeof(billed_paise)='integer' AND billed_paise>=0)
            );
            CREATE TABLE payments (
                id TEXT PRIMARY KEY,
                invoice_id TEXT NOT NULL REFERENCES invoices(id),
                amount_paise INTEGER NOT NULL
                    CHECK(typeof(amount_paise)='integer' AND amount_paise>0)
            );
            INSERT INTO drafts VALUES ('reference', 1, 'pending');
            INSERT INTO drafts VALUES ('rollback', 1, 'pending');
            INSERT INTO drafts VALUES ('stale', 2, 'pending');
            INSERT INTO drafts VALUES ('race', 1, 'pending');
            """
        )
        connection.close()

        checks["first_commit"] = (
            commit_probe(database, "reference", "key-1", "confirmed version 1")
            == "committed"
        )
        checks["same_key_same_payload_replay"] = (
            commit_probe(database, "reference", "key-1", "confirmed version 1")
            == "replay"
        )
        checks["same_key_changed_payload_rejected"] = (
            commit_probe(database, "reference", "key-1", "different request")
            == "key_conflict"
        )
        checks["different_key_cannot_recommit_draft"] = (
            commit_probe(database, "reference", "key-2", "confirmed version 1")
            == "version_or_state_conflict"
        )
        checks["stale_version_rejected"] = (
            commit_probe(database, "stale", "stale-key", "old summary")
            == "version_or_state_conflict"
        )

        try:
            commit_probe(database, "rollback", "rollback-key", "probe", fail_after_invoice=True)
        except RuntimeError:
            pass
        connection = connect(database)
        checks["atomic_rollback"] = (
            connection.execute("SELECT version, state FROM drafts WHERE id='rollback'").fetchone()
            == (1, "pending")
            and connection.execute("SELECT count(*) FROM operations WHERE key='rollback-key'").fetchone()[0] == 0
            and connection.execute("SELECT count(*) FROM invoices WHERE id='rollback'").fetchone()[0] == 0
        )
        try:
            connection.execute("INSERT INTO payments VALUES ('orphan', 'absent', 1)")
            checks["foreign_key_rejects_orphan"] = False
        except sqlite3.IntegrityError:
            checks["foreign_key_rejects_orphan"] = True
        for invalid, label in [(-1, "negative_payment_rejected"), (0.5, "fractional_paise_rejected")]:
            try:
                connection.execute("INSERT INTO payments VALUES (?, 'reference', ?)", (label, invalid))
                checks[label] = False
            except sqlite3.IntegrityError:
                checks[label] = True
        try:
            connection.execute("INSERT INTO operations VALUES ('unique-probe', 'reference', 'digest')")
            checks["unique_draft_commit_constraint"] = False
        except sqlite3.IntegrityError:
            checks["unique_draft_commit_constraint"] = True
        connection.close()

        barrier = threading.Barrier(2)

        def race(index: int) -> str:
            barrier.wait(timeout=5)
            return commit_probe(database, "race", f"race-{index}", "same summary")

        with ThreadPoolExecutor(max_workers=2) as executor:
            race_results = list(executor.map(race, [1, 2]))
        checks["two_connection_confirmation_race"] = sorted(race_results) == [
            "committed", "version_or_state_conflict"
        ]
        connection = connect(database)
        checks["persistent_after_close_reopen"] = (
            connection.execute("SELECT count(*) FROM invoices").fetchone()[0] == 2
            and connection.execute("SELECT count(*) FROM payments").fetchone()[0] == 2
            and connection.execute("SELECT sum(amount_paise) FROM payments").fetchone()[0] == 200_000
        )
        checks["database_integrity"] = (
            connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            and connection.execute("PRAGMA foreign_key_check").fetchall() == []
        )
        connection.close()

    if not all(checks.values()):
        raise AssertionError({name: passed for name, passed in checks.items() if not passed})
    return {
        "measured_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Disposable SQLite primitives and arithmetic only; not application, Docker or AI validation",
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "journal_mode": journal_mode,
        "checks": checks,
        "checks_passed": sum(checks.values()),
        "financial_reference": financial,
        "date_reference": {"local_date": reference.isoformat(), "timezone": "Asia/Kolkata", "next_friday": friday.isoformat()},
        "bandwidth_arithmetic_not_network_benchmark": {
            "pcm_10s_bytes": 16_000 * 2 * 10,
            "ideal_pcm_upload_seconds_at_1_Mbps": 16_000 * 2 * 10 * 8 / 1_000_000,
            "ideal_24_kbps_upload_seconds_for_10s_at_1_Mbps": 24_000 * 10 / 1_000_000,
        },
        "speech_benchmark_performed": False,
        "model_weights_downloaded": False,
    }


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
