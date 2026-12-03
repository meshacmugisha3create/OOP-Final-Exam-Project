"""Domain errors. A raised error always means: state was NOT changed."""

class SaccoError(Exception):
    """Base class for every rule violation."""

class ValidationError(SaccoError):
    """Bad input (name, phone, amount, product...)."""

class DuplicateError(SaccoError):
    """Duplicate member number or second open account of one product."""

class IllegalTransactionError(SaccoError):
    """Transaction kind not permitted on this account type."""

class InsufficientFundsError(SaccoError):
    """Operation would push the balance below zero."""

class MinimumBalanceError(SaccoError):
    """Withdrawal would breach the UGX 5,000 savings floor."""

class OverpaymentError(SaccoError):
    """Repayment exceeds the outstanding loan debt."""

class IllegalTransitionError(SaccoError):
    """Loan state machine refuses the requested transition."""

class AccountClosedError(SaccoError):
    """Posting attempted on a closed account."""
    