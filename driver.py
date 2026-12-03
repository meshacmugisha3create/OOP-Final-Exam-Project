"""Console driver: demonstrates the guards blocking illegal operations.
Run: python driver.py
"""
from decimal import Decimal
from sacco import (Sacco, Member, LoanOfficer, StudentMember, Withdrawable,
                   SaccoError, MinimumBalanceError)


def blocked(label, fn):
    try:
        fn()
        print(f"  ALLOWED  {label}")
    except SaccoError as exc:
        print(f"  BLOCKED  {label} -> {exc}")


def main():
    s = Sacco("Mukono Campus SACCO")
    print("== 1. Members and shares ==")
    amina = s.register_member(StudentMember(
        "Amina Nakato", "0772412345", "M-001", "UCU-S2026-001"))
    officer = s.add_officer(LoanOfficer("Brian Okello", "0701234567", "S-01"))
    amina.buy_shares(5)
    print(f"  {amina.name} shares: {amina.shares} (UGX {amina.share_value:,.2f})")
    blocked("duplicate member number", lambda: s.register_member(
        Member("Copy", "0772412345", "M-001")))

    print("== 2. Savings guards ==")
    sav = s.open_account(amina, "savings")
    sav.deposit("1000000.00", "opening deposit")
    blocked("withdraw below UGX 5,000 floor", lambda: sav.withdraw("999000.00"))
    blocked("negative deposit", lambda: sav.deposit("-10.00"))
    blocked("second savings account", lambda: s.open_account(amina, "savings"))
    print(f"  balance unchanged: UGX {sav.balance:,.2f}")

    print("== 3. Fixed deposit: no withdraw() at all (Liskov) ==")
    fd = s.open_account(amina, "fixed_deposit")
    fd.deposit("1000000.00")
    print(f"  hasattr(fd, 'withdraw') = {hasattr(fd, 'withdraw')}")

    print("== 4. Loan lifecycle ==")
    app = s.apply_for_loan(amina, "1000000.00", 12)
    blocked("disburse while PENDING", lambda: s.disburse_loan(app.reference))
    s.approve_loan(app.reference, officer)
    loan = s.disburse_loan(app.reference)
    blocked("overpayment", lambda: loan.repay("2000000.00"))
    print(f"  state: {app.state.name}, debt: UGX {loan.balance:,.2f}")

    print("== 5. One polymorphic interest loop ==")
    for entry in s.post_monthly_interest():
        print(f"  {entry.account_number:<10} {entry.kind}: UGX {entry.amount:,.2f}")

    print("== 6. New product joins the SAME loop (15 lines, no edits) ==")
    class YouthSavingsAccount(Withdrawable):
        product = "youth_savings"
        MINIMUM = Decimal("1000.00")
        def _annual_rate(self):
            return Decimal("0.06")
        def _check(self, kind, amount, projected):
            super()._check(kind, amount, projected)
            if kind == "withdrawal" and projected < self.MINIMUM:
                raise MinimumBalanceError("youth floor UGX 1,000.00")
    Sacco.register_product("youth_savings", YouthSavingsAccount)
    youth = s.open_account(amina, "youth_savings")
    youth.deposit("1000000.00")
    for entry in s.post_monthly_interest():
        print(f"  {entry.account_number:<10} {entry.kind}: UGX {entry.amount:,.2f}")

    print("== 7. Repay in full -> auto close (terminal) ==")
    s.repay_loan(app.reference, str(loan.balance))
    blocked("repay a CLOSED loan", lambda: s.repay_loan(app.reference, "1000.00"))
    print(f"  state: {app.state.name}")

    print("== 8. Reports ==")
    print(s.portfolio_report())
    print(s.member_statement(sav.number))


if __name__ == "__main__":
    main()
    