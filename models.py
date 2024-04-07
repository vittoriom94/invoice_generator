import datetime
import enum

from pydantic import BaseModel

import api
from constants import DEFAULT_CURRENCY


class CurrencyEnum(str, enum.Enum):
    EUR = "EUR"
    USD = "USD"


DEFAULT_CURRENCY_ENUM = CurrencyEnum(DEFAULT_CURRENCY)


class Reimbursement(BaseModel):
    name: str
    amount: float
    currency: CurrencyEnum


class InvoicePostData(BaseModel):
    startDate: datetime.date | None = None
    endDate: datetime.date | None = None
    reimbursements: list[Reimbursement] = []
    currentDate: datetime.date = datetime.date.today()

    def convert_currency(self):
        for reimbursement in self.reimbursements:
            if reimbursement.currency == DEFAULT_CURRENCY_ENUM:
                continue
            reimbursement.amount = reimbursement.amount * api.get_currency_rate(reimbursement.currency, DEFAULT_CURRENCY_ENUM)
            reimbursement.currency = DEFAULT_CURRENCY_ENUM
