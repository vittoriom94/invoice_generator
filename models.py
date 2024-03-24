import datetime
import enum

from pydantic import BaseModel

import api


class CurrencyEnum(str, enum.Enum):
    EUR = "EUR"
    USD = "USD"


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
            if reimbursement.currency == CurrencyEnum.EUR:
                continue
            reimbursement.amount = reimbursement.amount * api.get_currency_rate(reimbursement.currency, CurrencyEnum.EUR)
            reimbursement.currency = CurrencyEnum.EUR
