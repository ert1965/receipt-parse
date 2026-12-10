"""SQLite persistence for parsed receipts."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .parser import Receipt

SCHEMA = """
CREATE TABLE IF NOT EXISTS receipts (
    tx_hash TEXT PRIMARY KEY,
    block_number INTEGER NOT NULL,
    gas_used INTEGER NOT NULL,
    status INTEGER NOT NULL,
    log_count INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tx_hash TEXT NOT NULL REFERENCES receipts(tx_hash) ON DELETE CASCADE,
    address TEXT NOT NULL,
    topic_count INTEGER NOT NULL,
    data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_receipts_status ON receipts(status);
"""


class ReceiptStore:
    """Thin wrapper around a sqlite file holding receipts and their logs."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.path)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(SCHEMA)

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "ReceiptStore":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def save(self, receipts: list[Receipt]) -> int:
        written = 0
        with self._conn:
            for receipt in receipts:
                self._conn.execute(
                    "INSERT INTO receipts (tx_hash, block_number, gas_used, status, log_count)"
                    " VALUES (?, ?, ?, ?, ?)"
                    " ON CONFLICT(tx_hash) DO UPDATE SET"
                    " block_number=excluded.block_number, gas_used=excluded.gas_used,"
                    " status=excluded.status, log_count=excluded.log_count",
                    (
                        receipt.tx_hash,
                        receipt.block_number,
                        receipt.gas_used,
                        receipt.status,
                        receipt.log_count,
                    ),
                )
                self._conn.execute("DELETE FROM logs WHERE tx_hash = ?", (receipt.tx_hash,))
                self._conn.executemany(
                    "INSERT INTO logs (tx_hash, address, topic_count, data)"
                    " VALUES (?, ?, ?, ?)",
                    [
                        (receipt.tx_hash, log.address, len(log.topics), log.data)
                        for log in receipt.logs
                    ],
                )
                written += 1
        return written

    def failed(self) -> list[sqlite3.Row]:
        return list(
            self._conn.execute(
                "SELECT tx_hash, block_number, gas_used, log_count FROM receipts"
                " WHERE status = 0 ORDER BY block_number ASC, tx_hash ASC"
            )
        )

    def gas_total(self) -> int:
        row = self._conn.execute(
            "SELECT COALESCE(SUM(gas_used), 0) AS total FROM receipts"
        ).fetchone()
        return int(row["total"])

    def counts(self) -> tuple[int, int]:
        row = self._conn.execute(
            "SELECT COUNT(*) AS total, COALESCE(SUM(status = 0), 0) AS failed FROM receipts"
        ).fetchone()
        return int(row["total"]), int(row["failed"])
