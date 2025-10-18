import datetime

from pydantic import BaseModel, Field

from src import api
from config import get_config


class Reimbursement(BaseModel):
    name: str
    additional_info: str | None = Field(default=None, alias="additionalInfo")
    amount: float
    currency: str  # ISO 4217: https://en.wikipedia.org/wiki/ISO_4217
    date: datetime.date = Field(default_factory=datetime.date.today)
    invoiced_to_employer: bool = Field(default=False, alias="invoicedToEmployer")
    filename: str


class InvoicePostData(BaseModel):
    startDate: datetime.date | None = None
    endDate: datetime.date | None = None
    reimbursements: list[Reimbursement] = []
    reason_for_reimbursements: str | None = Field(
        default=None, alias="reimbursementsReason"
    )
    currentDate: datetime.date = Field(default_factory=datetime.date.today)

    def convert_currency(self):
        for reimbursement in self.reimbursements:
            if reimbursement.currency == get_config().default_currency:
                continue
            reimbursement.amount = reimbursement.amount * api.get_currency_rate(
                reimbursement.currency, get_config().default_currency
            )
            reimbursement.currency = get_config().default_currency
