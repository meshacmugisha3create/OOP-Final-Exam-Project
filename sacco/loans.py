"""LoanApplication state machine. REJECTED and CLOSED are terminal."""
from datetime import datetime, timezone
from enum import Enum, auto

from sacco.people import LoanOfficer
from .errors import IllegalTransitionError, ValidationError
from .money import to_money


class LoanState(Enum):
    PENDING = auto()
    APPROVED = auto()
    REJECTED = auto()
    DISBURSED = auto()
    DEFAULTED = auto()
    CLOSED = auto()


# action -> (legal source states, target state)
_TRANSITIONS = {
    "approve":      (frozenset({LoanState.PENDING}),   LoanState.APPROVED),
    "reject":       (frozenset({LoanState.PENDING}),   LoanState.REJECTED),
    "disburse":     (frozenset({LoanState.APPROVED}),  LoanState.DISBURSED),
    "flag_default": (frozenset({LoanState.DISBURSED}), LoanState.DEFAULTED),
    "close":        (frozenset({LoanState.DISBURSED,
                                LoanState.DEFAULTED}), LoanState.CLOSED),
}
TERMINAL_STATES = frozenset({LoanState.REJECTED, LoanState.CLOSED})


class LoanApplication:
    def __init__(self, reference, member, principal, term_months=12):
        principal = to_money(principal)
        if principal <= 0:
            raise ValidationError("principal must be positive")
        if term_months <= 0:
            raise ValidationError("term must be positive")
        self.__reference = reference
        self.__member = member
        self.__principal = principal
        self.__term_months = term_months
        self.__state = LoanState.PENDING
        self.__history = [(datetime.now(timezone.utc),
                           LoanState.PENDING, "applied")]

    @property
    def reference(self):
        return self.__reference

    @property
    def member(self):
        return self.__member

    @property
    def principal(self):
        return self.__principal

    @property
    def term_months(self):
        return self.__term_months

    @property
    def state(self):
        return self.__state

    @property
    def history(self):
        return tuple(self.__history)

    def assert_can(self, action):
        """Legality check WITHOUT mutation (used before money moves)."""
        sources, _ = _TRANSITIONS[action]
        if self.__state not in sources:
            raise IllegalTransitionError(
                f"{action}() illegal from {self.__state.name}")

    def __transition(self, action, note=""):
        self.assert_can(action)
        _, target = _TRANSITIONS[action]
        self.__state = target
        self.__history.append((datetime.now(timezone.utc), target, note))

    def approve(self, officer):
        self.__transition("approve", f"approved by {officer.name}")

    def reject(self, officer, reason=""):
        self.__transition("reject", reason or f"rejected by {officer.name}")

    def disburse(self):
        self.__transition("disburse")

    def flag_default(self):
        self.__transition("flag_default")

    def close(self):
        self.__transition("close")



from sacco import Sacco, Member

s = Sacco("Mukono Campus SACCO")
m = s.register_member(Member("Epaja", "0771234567", "M-001"))
sav = s.open_account(m, "savings")
sav.deposit("10000.00")

print(sav.balance, len(sav.ledger))

