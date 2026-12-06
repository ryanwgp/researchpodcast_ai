"""Quarantine for model outputs that fail parsing, schema or a rule (DECISIONS D18).

Records are written when the stage finishes, because the outcome (repaired on retry, or failed
after retries) is only known then. S3 + DynamoDB storage comes with the AWS build; tests and
local runs use the in-memory sink.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Protocol

from .schemas import schema_errors


class QuarantineSink(Protocol):
    def write(self, record: dict) -> None: ...


@dataclass
class MemoryQuarantine:
    records: list[dict] = field(default_factory=list)

    def write(self, record: dict) -> None:
        errs = schema_errors("quarantine_record.schema.json", record)
        if errs:  # a malformed quarantine record is a bug in our code, not the model's
            raise ValueError(f"invalid quarantine record: {errs}")
        self.records.append(record)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
