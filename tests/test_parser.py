"""Tests for receipt parsing and the sqlite mirror."""

import json
import tempfile
import unittest
from pathlib import Path

from receipt_parse.parser import Receipt, ReceiptError, parse_file, summarise
from receipt_parse.store import ReceiptStore

SAMPLE = [
    {
        "transactionHash": "0xAAA1",
        "blockNumber": "0x10",
        "gasUsed": "0x5208",
        "status": "0x1",
        "logs": [
            {"address": "0xDead", "topics": ["0x01", "0x02"], "data": "0x"},
        ],
    },
    {
        "transactionHash": "0xBBB2",
        "blockNumber": 17,
        "gasUsed": 21000,
        "status": 0,
        "logs": [],
    },
]


def write_sample(directory: Path, payload) -> Path:
    path = directory / "receipts.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


class ParserTest(unittest.TestCase):
    def test_hex_quantities(self):
        receipt = Receipt.from_json(SAMPLE[0])
        self.assertEqual(receipt.block_number, 16)
        self.assertEqual(receipt.gas_used, 21000)
        self.assertFalse(receipt.failed)
        self.assertEqual(receipt.log_count, 1)
        self.assertEqual(receipt.tx_hash, "0xaaa1")

    def test_failed_receipt(self):
        receipt = Receipt.from_json(SAMPLE[1])
        self.assertTrue(receipt.failed)
        self.assertEqual(receipt.log_count, 0)

    def test_missing_hash_raises(self):
        with self.assertRaises(ReceiptError):
            Receipt.from_json({"gasUsed": 1})

    def test_wrapped_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_sample(Path(tmp), {"receipts": SAMPLE})
            self.assertEqual(len(parse_file(path)), 2)

    def test_summary_mentions_state(self):
        text = summarise(Receipt.from_json(SAMPLE[1]))
        self.assertIn("failed", text)
        self.assertIn("gas=21000", text)


class StoreTest(unittest.TestCase):
    def test_roundtrip_is_idempotent(self):
        receipts = [Receipt.from_json(item) for item in SAMPLE]
        with tempfile.TemporaryDirectory() as tmp:
            with ReceiptStore(Path(tmp) / "receipts.db") as store:
                self.assertEqual(store.save(receipts), 2)
                self.assertEqual(store.save(receipts), 2)
                self.assertEqual(store.counts(), (2, 1))
                self.assertEqual(store.gas_total(), 42000)
                failed = [row["tx_hash"] for row in store.failed()]
                self.assertEqual(failed, ["0xbbb2"])


if __name__ == "__main__":
    unittest.main()
