"""Account tree.

Account -> Withdrawable -> SavingsAccount
Account -> FixedDepositAccount          (no withdraw(): Liskov preserved)
Account -> LoanAccount                  (balance = outstanding debt)

__post() is the SINGLE guarded mutation point. Subclasses customise the
protected hook _check(); they can never touch __balance directly.
"""
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4
from .errors import (AccountClosedError, IllegalTransactionError,
                     InsufficientFundsError, MinimumBalanceError,
                     OverpaymentError)
from .ledger import LedgerEntry
from .money import to_money
from .transactions import Deposit, LoanDisbursement, LoanRepayment, Withdrawal


# Base class: account types reuse balance, ledger, and guarded transaction logic.
class Account:
    product = "account"
    allowed_kinds = frozenset({"deposit", "interest"})

    def __init__(self, number, owner):
        self.__number = number
        self.__owner = owner
        # Encapsulation: only guarded posting code can change the private balance.
        self.__balance = to_money("0.00")     # name-mangled private state
        self.__ledger = []
        self.__open = True

    @property
    def number(self):
        return self.__number

    @property
    def owner(self):
        return self.__owner

    @property
    def balance(self):                        # read-only: no setter exists
        return self.__balance

    @property
    def is_open(self):
        return self.__open

    @property
    def ledger(self):                         # immutable tuple view
        return tuple(self.__ledger)

    def deposit(self, amount, note=""):
        return self._post_transaction(Deposit(amount, note))

    # Polymorphism: subclasses provide their rate through _annual_rate().
    def post_interest(self):
        """Template method: same message, rate supplied by each subclass."""
        if not self.__open or self.__balance <= 0:
            return None
        interest = to_money(self.__balance * self._annual_rate() / 12)
        if interest <= 0:
            return None
        return self.__post("interest", interest, "monthly interest")

    def close(self):
        self.__open = False

    # ---- protected hooks (subclasses vary these, public API stays stable)
    def _annual_rate(self):
        return Decimal("0.00")

    def _check(self, kind, amount, projected):
        if projected < 0:
            raise InsufficientFundsError("no negative balance allowed")

    def _post_transaction(self, txn):
        return self.__post(txn.kind, txn.signed_amount, txn.note)

    # ---- the single guarded mutation point
    def __post(self, kind, signed_amount, note):
        if not self.__open:
            raise AccountClosedError(f"{self.__number} is closed")
        if kind not in self.allowed_kinds:
            raise IllegalTransactionError(
                f"{kind} not permitted on {self.product}")
        signed_amount = to_money(signed_amount)
        projected = to_money(self.__balance + signed_amount)
        self._check(kind, signed_amount, projected)   # raises -> nothing changes
        entry = LedgerEntry(uuid4().hex[:10].upper(), self.__number,
                            datetime.now(timezone.utc), kind,
                            signed_amount, projected, note)
        self.__balance = projected                    # mutate only after checks
        self.__ledger.append(entry)
        return entry


# Inheritance: only products that support withdrawals inherit this behavior.
class Withdrawable(Account):
    """Only accounts that truly support withdrawals inherit withdraw()."""
    allowed_kinds = frozenset({"deposit", "withdrawal", "interest"})

    def withdraw(self, amount, note=""):
        return self._post_transaction(Withdrawal(amount, note))


# Inheritance: savings adds its rate and minimum-balance rule to Withdrawable.
class SavingsAccount(Withdrawable):
    product = "savings"
    MINIMUM_BALANCE = to_money("5000.00")

    def _annual_rate(self):
        return Decimal("0.03")

    def _check(self, kind, amount, projected):
        super()._check(kind, amount, projected)
        if kind == "withdrawal" and projected < self.MINIMUM_BALANCE:
            raise MinimumBalanceError(
                f"savings floor is UGX {self.MINIMUM_BALANCE:,.2f}")


# Inheritance: fixed deposits inherit Account directly, so they have no withdraw().
class FixedDepositAccount(Account):
    """Deliberately NOT Withdrawable: it never promises withdraw()."""
    product = "fixed_deposit"

    def _annual_rate(self):
        return Decimal("0.09")


# Inheritance: loans reuse Account posting while defining debt-specific rules.
class LoanAccount(Account):
    """Balance tracks outstanding debt (positive). Not withdrawable."""
    product = "loan"
    allowed_kinds = frozenset({"disbursement", "repayment", "interest"})

    def _annual_rate(self):
        return Decimal("0.18")

    def disburse(self, amount, note=""):
        return self._post_transaction(LoanDisbursement(amount, note))

    def repay(self, amount, note=""):
        return self._post_transaction(LoanRepayment(amount, note))

    def _check(self, kind, amount, projected):
        if kind == "repayment" and projected < 0:
            raise OverpaymentError("repayment exceeds outstanding debt")
        super()._check(kind, amount, projected)
        