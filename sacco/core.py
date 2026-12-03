"""Sacco: the single entry point. Owns all collections and reports."""
from decimal import Decimal
from .accounts import Account, FixedDepositAccount, LoanAccount, SavingsAccount
from .errors import DuplicateError, ValidationError
from .loans import LoanApplication, LoanState
from .money import to_money


class Sacco:
    PRODUCTS = {"savings": SavingsAccount,
                "fixed_deposit": FixedDepositAccount,
                "loan": LoanAccount}

    def __init__(self, name):
        self.__name = name
        self.__members = {}
        self.__officers = {}
        self.__accounts = {}
        self.__loans = {}
        self.__loan_accounts = {}
        self.__seq = 0

    @property
    def name(self):
        return self.__name

    @property
    def members(self):
        return tuple(self.__members.values())

    @property
    def accounts(self):
        return tuple(self.__accounts.values())

    @property
    def loans(self):
        return tuple(self.__loans.values())

    @classmethod
    def register_product(cls, name, account_cls):
        """Extension point: new product joins the loop with zero loop edits."""
        if not issubclass(account_cls, Account):
            raise ValidationError("product must be an Account subclass")
        cls.PRODUCTS[name] = account_cls

    def register_member(self, member):
        if member.member_number in self.__members:
            raise DuplicateError(f"member {member.member_number} exists")
        self.__members[member.member_number] = member
        return member

    def add_officer(self, officer):
        if officer.staff_number in self.__officers:
            raise DuplicateError(f"officer {officer.staff_number} exists")
        self.__officers[officer.staff_number] = officer
        return officer

    def open_account(self, member, product):
        if product not in self.PRODUCTS:
            raise ValidationError(f"unknown product {product!r}")
        if member.member_number not in self.__members:
            raise ValidationError("register the member first")
        for acc in self.__accounts.values():          # one open account/product
            if acc.owner is member and acc.product == product and acc.is_open:
                raise DuplicateError(f"one open {product} account per member")
        self.__seq += 1
        number = f"{product[:3].upper()}-{self.__seq:04d}"
        account = self.PRODUCTS[product](number, member)
        self.__accounts[number] = account
        return account

    def account(self, number):
        return self.__accounts[number]

    def apply_for_loan(self, member, principal, term_months=12):
        self.__seq += 1
        ref = f"LN-{self.__seq:04d}"
        app = LoanApplication(ref, member, principal, term_months)
        self.__loans[ref] = app
        return app

    def approve_loan(self, ref, officer):
        self.__loans[ref].approve(officer)

    def reject_loan(self, ref, officer, reason=""):
        self.__loans[ref].reject(officer, reason)

    def disburse_loan(self, ref):
        app = self.__loans[ref]
        app.assert_can("disburse")            # 1. state checked before money
        account = self.open_account(app.member, "loan")
        account.disburse(app.principal, f"loan {ref}")   # 2. guarded posting
        app.disburse()                        # 3. transition last
        self.__loan_accounts[ref] = account
        return account

    def loan_account(self, ref):
        return self.__loan_accounts[ref]

    def repay_loan(self, ref, amount):
        app, account = self.__loans[ref], self.__loan_accounts[ref]
        entry = account.repay(amount, f"repayment {ref}")
        if account.balance == 0:              # fully repaid -> auto close
            app.close()
            account.close()
        return entry

    def flag_default(self, ref):
        self.__loans[ref].flag_default()

    def close_loan(self, ref):
        self.__loans[ref].close()
        self.__loan_accounts[ref].close()

    def post_monthly_interest(self):
        posted = []
        for account in self.accounts:         # POLYMORPHIC LOOP: no isinstance,
            entry = account.post_interest()   # no type switching, ever
            if entry is not None:
                posted.append(entry)
        return tuple(posted)

    def portfolio_report(self):
        deposits = to_money(sum((a.balance for a in self.__accounts.values()
                                 if a.product != "loan"), Decimal("0")))
        outstanding = to_money(sum((a.balance for a in self.__accounts.values()
                                    if a.product == "loan"), Decimal("0")))
        lines = [f"{self.__name} - portfolio report",
                 f"members: {len(self.__members)}",
                 f"total deposits: UGX {deposits:,.2f}",
                 f"loans outstanding: UGX {outstanding:,.2f}"]
        for state in LoanState:
            n = sum(1 for l in self.__loans.values() if l.state is state)
            if n:
                lines.append(f"loans {state.name}: {n}")
        return "\n".join(lines)

    def member_statement(self, number):
        acc = self.__accounts[number]
        rows = [f"statement {acc.number} ({acc.product}) - {acc.owner.name}"]
        for e in acc.ledger:
            rows.append(f"{e.timestamp:%Y-%m-%d %H:%M} {e.kind:<13}"
                        f"{e.amount:>14,.2f} -> {e.balance_after:>14,.2f}")
        rows.append(f"balance: UGX {acc.balance:,.2f}")
        return "\n".join(rows)
    