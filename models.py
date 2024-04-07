import datetime
import enum

from pydantic import BaseModel

import api
from constants import DEFAULT_CURRENCY


class Reimbursement(BaseModel):
    name: str
    amount: float
    currency: str  # ISO 4217: https://en.wikipedia.org/wiki/ISO_4217


class InvoicePostData(BaseModel):
    startDate: datetime.date | None = None
    endDate: datetime.date | None = None
    reimbursements: list[Reimbursement] = []
    currentDate: datetime.date = datetime.date.today()

    def convert_currency(self):
        for reimbursement in self.reimbursements:
            if reimbursement.currency == DEFAULT_CURRENCY:
                continue
            reimbursement.amount = reimbursement.amount * api.get_currency_rate(reimbursement.currency, DEFAULT_CURRENCY)
            reimbursement.currency = DEFAULT_CURRENCY
