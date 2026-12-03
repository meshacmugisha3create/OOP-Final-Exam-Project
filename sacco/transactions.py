"""Transaction tree: one base record, four concrete kinds."""
from datetime import datetime, timezone
from uuid import uuid4
try:
    from .errors import ValidationError
    from .money import to_money
except ImportError:
    from errors import ValidationError
    from money import to_money


class Transaction:
    """Base posted record. Subclasses only set kind and direction."""
    kind = "transaction"
    direction = 0

    def __init__(self, amount, note=""):
        amount = to_money(amount)
        if amount <= 0:
            raise ValidationError("transaction amount must be positive")
        self.__amount = amount
        self.__note = note
        self.__reference = uuid4().hex[:10].upper()
        self.__created_at = datetime.now(timezone.utc)

    @property
    def amount(self):
        return self.__amount

    @property
    def note(self):
        return self.__note

    @property
    def reference(self):
        return self.__reference

    @property
    def created_at(self):
        return self.__created_at

    @property
    def signed_amount(self):
        return to_money(self.__amount * self.direction)


class Deposit(Transaction):
    kind, direction = "deposit", 1


class Withdrawal(Transaction):
    kind, direction = "withdrawal", -1


class LoanDisbursement(Transaction):
    kind, direction = "disbursement", 1      # debt grows


class LoanRepayment(Transaction):
    kind, direction = "repayment", -1        # debt shrinks
    