"""Immutable audit record: frozen dataclass, never edited after posting."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class LedgerEntry:
    entry_id: str
    account_number: str
    timestamp: datetime
    kind: str
    amount: Decimal          # signed: +credit / -debit
    balance_after: Decimal
    note: str = ""
    