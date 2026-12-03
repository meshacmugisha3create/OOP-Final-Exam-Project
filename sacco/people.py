"""People tree: Person -> Member / LoanOfficer; Member -> StudentMember."""
import re
from .errors import ValidationError
from .money import to_money

PHONE_RE = re.compile(r"(?:\+256|0)7\d{8}")   # Ugandan mobile format


class Person:
    """Shared personal details, validated once at the root."""

    def __init__(self, name, phone):
        name = name.strip()
        if not name:
            raise ValidationError("name is required")
        self.__name = name
        self.__phone = None
        self.phone = phone                      # setter validates

    @property
    def name(self):
        return self.__name

    @property
    def phone(self):
        return self.__phone

    @phone.setter
    def phone(self, value):
        value = value.strip()
        if not PHONE_RE.fullmatch(value):
            raise ValidationError(f"invalid Ugandan phone: {value!r}")
        self.__phone = value


class Member(Person):
    """SACCO member: membership number and shares."""
    SHARE_PRICE = to_money("10000.00")

    def __init__(self, name, phone, member_number):
        super().__init__(name, phone)
        member_number = member_number.strip()
        if not member_number:
            raise ValidationError("member number is required")
        self.__member_number = member_number
        self.__shares = 0

    @property
    def member_number(self):
        return self.__member_number

    @property
    def shares(self):
        return self.__shares

    @property
    def share_value(self):
        return to_money(self.__shares * self.SHARE_PRICE)

    def buy_shares(self, count):
        if not isinstance(count, int) or count <= 0:
            raise ValidationError("share count must be a positive integer")
        self.__shares += count
        return self.share_value


class LoanOfficer(Person):
    """Officer responsible for loan decisions."""

    def __init__(self, name, phone, staff_number):
        super().__init__(name, phone)
        staff_number = staff_number.strip()
        if not staff_number:
            raise ValidationError("staff number is required")
        self.__staff_number = staff_number

    @property
    def staff_number(self):
        return self.__staff_number


class StudentMember(Member):
    """Exactly 12 lines: Person and Member do all the rest."""
    def __init__(self, name, phone, member_number, student_id):
        super().__init__(name, phone, member_number)
        student_id = student_id.strip()
        if not student_id:
            raise ValidationError("student id is required")
        self.__student_id = student_id

    @property
    def student_id(self):
        return self.__student_id
    