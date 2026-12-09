"""Parse Ethereum-style transaction receipts from JSON documents."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable


class ReceiptError(ValueError):
    """Raised when a receipt document cannot be understood."""


def _to_int(value: Any, default: int = 0) -> int:
    if value is None:
        return default
    if isinstance(value, bool):
        raise ReceiptError("a boolean is not a quantity")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return default
        if text.lower().startswith("0x"):
            return int(text, 16)
        return int(text, 10)
    raise ReceiptError(f"unsupported quantity: {value!r}")


@dataclass(slots=True)
class LogEntry:
    address: str
    topics: tuple[str, ...] = ()
    data: str = "0x"

    @classmethod
    def from_json(cls, raw: dict) -> "LogEntry":
        topics = tuple(str(topic).lower() for topic in raw.get("topics") or [])
        return cls(
            address=str(raw.get("address", "")).lower(),
            topics=topics,
            data=str(raw.get("data", "0x")),
        )


@dataclass(slots=True)
class Receipt:
    tx_hash: str
    block_number: int
    gas_used: int
    status: int
    logs: list[LogEntry] = field(default_factory=list)

    @property
    def failed(self) -> bool:
        return self.status == 0

    @property
    def log_count(self) -> int:
        return len(self.logs)

    @classmethod
    def from_json(cls, raw: dict) -> "Receipt":
        if not isinstance(raw, dict):
            raise ReceiptError("a receipt must be a json object")
        tx_hash = str(raw.get("transactionHash") or raw.get("txHash") or "")
        if not tx_hash:
            raise ReceiptError("receipt is missing transactionHash")
        logs_raw = raw.get("logs") or []
        if not isinstance(logs_raw, list):
            raise ReceiptError("logs must be a list")
        return cls(
            tx_hash=tx_hash.lower(),
            block_number=_to_int(raw.get("blockNumber")),
            gas_used=_to_int(raw.get("gasUsed")),
            status=_to_int(raw.get("status"), default=1),
            logs=[LogEntry.from_json(item) for item in logs_raw if isinstance(item, dict)],
        )


def load_document(path: Path) -> list[dict]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ReceiptError(f"{path}: invalid json ({exc.msg})") from exc
    if isinstance(payload, dict):
        payload = payload.get("receipts", [payload])
    if not isinstance(payload, list):
        raise ReceiptError(f"{path}: expected a list of receipts")
    return payload


def parse_file(path: Path) -> list[Receipt]:
    return [Receipt.from_json(item) for item in load_document(path)]


def parse_paths(paths: Iterable[Path]) -> list[Receipt]:
    receipts: list[Receipt] = []
    for path in paths:
        receipts.extend(parse_file(path))
    return receipts


def summarise(receipt: Receipt) -> str:
    state = "failed" if receipt.failed else "ok"
    return (
        f"{receipt.tx_hash[:18]}  block={receipt.block_number}  "
        f"gas={receipt.gas_used}  logs={receipt.log_count}  {state}"
    )
