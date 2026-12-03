"""30 unit tests. Run: python -m unittest discover -s tests -v"""
import dataclasses
import unittest
from decimal import Decimal

from sacco import (Sacco, Member, LoanOfficer, StudentMember, Withdrawable,
                   LoanState, ValidationError, DuplicateError,
                   MinimumBalanceError, OverpaymentError,
                   IllegalTransitionError)
from sacco.money import to_money


def funded_sacco():
    s = Sacco("Mukono Campus SACCO")
    m = s.register_member(Member("Amina Nakato", "0772412345", "M-001"))
    o = s.add_officer(LoanOfficer("Brian Okello", "0701234567", "S-01"))
    sav = s.open_account(m, "savings")
    sav.deposit("10000.00", "opening deposit")
    return s, m, o, sav


class TestEncapsulation(unittest.TestCase):                      # 7 tests
    def test_balance_has_no_setter(self):
        _, _, _, sav = funded_sacco()
        with self.assertRaises(AttributeError):
            sav.balance = Decimal("999999.00")

    def test_balance_is_name_mangled(self):
        _, _, _, sav = funded_sacco()
        self.assertTrue(hasattr(sav, "_Account__balance"))
        self.assertFalse(hasattr(sav, "__balance"))

    def test_invalid_phone_rejected_at_construction(self):
        with self.assertRaises(ValidationError):
            Member("Bad Phone", "12345", "M-009")

    def test_phone_setter_validates(self):
        m = Member("Amina", "0772412345", "M-001")
        m.phone = "+256701234567"
        self.assertEqual(m.phone, "+256701234567")
        with self.assertRaises(ValidationError):
            m.phone = "not-a-phone"

    def test_ledger_exposed_as_tuple(self):
        _, _, _, sav = funded_sacco()
        self.assertIsInstance(sav.ledger, tuple)

    def test_ledger_entry_is_frozen(self):
        _, _, _, sav = funded_sacco()
        with self.assertRaises(dataclasses.FrozenInstanceError):
            sav.ledger[0].amount = Decimal("1.00")

    def test_fixed_deposit_has_no_withdraw(self):
        s, m, _, _ = funded_sacco()
        fd = s.open_account(m, "fixed_deposit")
        self.assertFalse(hasattr(fd, "withdraw"))


class TestMoneyGuards(unittest.TestCase):                        # 6 tests
    def test_deposit_increases_balance(self):
        _, _, _, sav = funded_sacco()
        sav.deposit("2500.00")
        self.assertEqual(sav.balance, to_money("12500.00"))

    def test_withdraw_decreases_balance(self):
        _, _, _, sav = funded_sacco()
        sav.withdraw("5000.00")
        self.assertEqual(sav.balance, to_money("5000.00"))  # floor inclusive

    def test_non_positive_amount_rejected(self):
        _, _, _, sav = funded_sacco()
        for bad in ("0.00", "-50.00"):
            with self.assertRaises(ValidationError):
                sav.deposit(bad)

    def test_withdraw_below_minimum_raises(self):
        _, _, _, sav = funded_sacco()
        with self.assertRaises(MinimumBalanceError):
            sav.withdraw("6000.00")          # would leave 4,000 < 5,000

    def test_failed_operation_leaves_state_unchanged(self):
        _, _, _, sav = funded_sacco()
        before, entries = sav.balance, len(sav.ledger)
        with self.assertRaises(MinimumBalanceError):
            sav.withdraw("9000.00")
        self.assertEqual(sav.balance, before)
        self.assertEqual(len(sav.ledger), entries)

    def test_overpayment_rejected(self):
        s, m, o, _ = funded_sacco()
        app = s.apply_for_loan(m, "500000.00")
        s.approve_loan(app.reference, o)
        loan = s.disburse_loan(app.reference)
        with self.assertRaises(OverpaymentError):
            loan.repay("600000.00")
        self.assertEqual(loan.balance, to_money("500000.00"))


class TestLoanLifecycle(unittest.TestCase):                      # 6 tests
    def setUp(self):
        self.s, self.m, self.o, _ = funded_sacco()
        self.app = self.s.apply_for_loan(self.m, "500000.00")

    def test_approve_from_pending(self):
        self.app.approve(self.o)
        self.assertIs(self.app.state, LoanState.APPROVED)

    def test_reject_is_terminal(self):
        self.app.reject(self.o, "insufficient shares")
        with self.assertRaises(IllegalTransitionError):
            self.app.approve(self.o)

    def test_disburse_requires_approved(self):
        with self.assertRaises(IllegalTransitionError):
            self.s.disburse_loan(self.app.reference)   # still PENDING
        self.assertIs(self.app.state, LoanState.PENDING)

    def test_flag_default_from_disbursed(self):
        self.s.approve_loan(self.app.reference, self.o)
        self.s.disburse_loan(self.app.reference)
        self.s.flag_default(self.app.reference)
        self.assertIs(self.app.state, LoanState.DEFAULTED)

    def test_close_from_defaulted(self):
        self.s.approve_loan(self.app.reference, self.o)
        self.s.disburse_loan(self.app.reference)
        self.s.flag_default(self.app.reference)
        self.s.close_loan(self.app.reference)
        self.assertIs(self.app.state, LoanState.CLOSED)

    def test_closed_is_terminal(self):
        self.s.approve_loan(self.app.reference, self.o)
        self.s.disburse_loan(self.app.reference)
        self.s.repay_loan(self.app.reference, "500000.00")  # auto-close
        self.assertIs(self.app.state, LoanState.CLOSED)
        with self.assertRaises(IllegalTransitionError):
            self.app.approve(self.o)
        with self.assertRaises(IllegalTransitionError):
            self.app.flag_default()
        with self.assertRaises(IllegalTransitionError):
            self.app.close()


class TestPolymorphicInterest(unittest.TestCase):                # 4 tests
    def test_savings_monthly_interest_2500(self):
        _, _, _, sav = funded_sacco()
        sav.deposit("990000.00")             # balance 1,000,000
        entry = sav.post_interest()
        self.assertEqual(entry.amount, to_money("2500.00"))

    def test_fixed_deposit_monthly_interest_7500(self):
        s, m, _, _ = funded_sacco()
        fd = s.open_account(m, "fixed_deposit")
        fd.deposit("1000000.00")
        self.assertEqual(fd.post_interest().amount, to_money("7500.00"))

    def test_loan_monthly_interest_15000(self):
        s, m, o, _ = funded_sacco()
        app = s.apply_for_loan(m, "1000000.00")
        s.approve_loan(app.reference, o)
        loan = s.disburse_loan(app.reference)
        s.post_monthly_interest()
        self.assertEqual(loan.balance, to_money("1015000.00"))

    def test_new_product_joins_loop_without_edits(self):
        class YouthSavingsAccount(Withdrawable):      # ~15-line extension
            product = "youth_savings"
            def _annual_rate(self):
                return Decimal("0.06")
        Sacco.register_product("youth_savings", YouthSavingsAccount)
        s, m, _, sav = funded_sacco()
        sav.deposit("990000.00")
        youth = s.open_account(m, "youth_savings")
        youth.deposit("1000000.00")
        s.post_monthly_interest()            # SAME loop handles the new type
        self.assertEqual(youth.balance, to_money("1005000.00"))
        self.assertEqual(sav.balance, to_money("1002500.00"))


class TestLedgerAndReports(unittest.TestCase):                   # 4 tests
    def test_ledger_records_balance_after(self):
        _, _, _, sav = funded_sacco()
        sav.deposit("1000.00")
        self.assertEqual(sav.ledger[-1].balance_after, to_money("11000.00"))

    def test_ledger_grows_only_on_success(self):
        _, _, _, sav = funded_sacco()
        n = len(sav.ledger)
        with self.assertRaises(MinimumBalanceError):
            sav.withdraw("9999.00")
        self.assertEqual(len(sav.ledger), n)

    def test_portfolio_report_totals(self):
        s, m, o, sav = funded_sacco()
        app = s.apply_for_loan(m, "200000.00")
        s.approve_loan(app.reference, o)
        s.disburse_loan(app.reference)
        report = s.portfolio_report()
        self.assertIn("total deposits: UGX 10,000.00", report)
        self.assertIn("loans outstanding: UGX 200,000.00", report)

    def test_one_open_account_per_product(self):
        s, m, _, _ = funded_sacco()
        with self.assertRaises(DuplicateError):
            s.open_account(m, "savings")


class TestMemberValidation(unittest.TestCase):                   # 3 tests
    def test_duplicate_member_number_rejected(self):
        s, _, _, _ = funded_sacco()
        with self.assertRaises(DuplicateError):
            s.register_member(Member("Copy Cat", "0772412345", "M-001"))

    def test_student_member_inherits_person_validation(self):
        with self.assertRaises(ValidationError):
            StudentMember("Bad", "0000", "M-010", "S2026-001")
        ok = StudentMember("Grace", "0772412345", "M-010", "S2026-001")
        self.assertEqual(ok.student_id, "S2026-001")
        self.assertEqual(ok.name, "Grace")   # inherited from Person

    def test_share_purchase_rules(self):
        m = Member("Amina", "0772412345", "M-001")
        m.buy_shares(5)
        self.assertEqual(m.share_value, to_money("50000.00"))
        with self.assertRaises(ValidationError):
            m.buy_shares(0)


if __name__ == "__main__":
    unittest.main()
    