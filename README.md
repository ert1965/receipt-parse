# receipt-parse

Point it at a pile of `eth_getTransactionReceipt` JSON and it prints gas used and
log counts per transaction. Hex quantities (`0x1a2b`) are accepted wherever a
number is expected.

    python -m receipt_parse.cli receipts.json --failed-only
    python -m receipt_parse.cli receipts.json --db out/receipts.db --summary

`--db` mirrors the parsed rows into sqlite and prints stored/failed totals; the
schema lives in `receipt_parse/store.py`.

Exit code 0 on a clean run, 2 when the input cannot be read. Tests run with
`python -m unittest discover -s tests`.
