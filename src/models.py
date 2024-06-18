import datetime
import importlib
import typing
from typing import Callable

from pydantic import BaseModel, Field, model_validator

from . import api
from .constants import DEFAULT_CURRENCY


class FileWithNameInterface(typing.Protocol):
    filename: str
    data: bytes

    def __init__(self, filename: str, data: bytes):
        self.filename = filename
        self.data = data

    async def read(self) -> bytes:
        return self.data


class Reimbursement(BaseModel):
    name: str
    additional_info: str | None = Field(default=None, alias="additionalInfo")
    amount: float
    currency: str  # ISO 4217: https://en.wikipedia.org/wiki/ISO_4217
    date: datetime.date = Field(default_factory=datetime.date.today)


class InvoicePostData(BaseModel):
    startDate: datetime.date | None = None
    endDate: datetime.date | None = None
    reimbursements: list[Reimbursement] = []
    reason_for_reimbursements: str | None = Field(default=None, alias="reasonForReimbursements")
    currentDate: datetime.date = Field(default_factory=datetime.date.today)

    def convert_currency(self):
        for reimbursement in self.reimbursements:
            if reimbursement.currency == DEFAULT_CURRENCY:
                continue
            reimbursement.amount = reimbursement.amount * api.get_currency_rate(reimbursement.currency, DEFAULT_CURRENCY)
            reimbursement.currency = DEFAULT_CURRENCY


class Plugin(BaseModel):
    name: str
    enabled: bool
    config: dict

    run: Callable[[dict, InvoicePostData, bytes, list[FileWithNameInterface]], None]

    @model_validator(mode="before")
    def validate_run(self, data: typing.Any) -> typing.Self:
        if "name" not in data:
            raise ValueError("Plugin name is required")

        try:
            module = importlib.import_module(f"src.plugins.{data['name']}")
        except ModuleNotFoundError:
            raise ValueError(f"Plugin {data['name']} not found")

        if not hasattr(module, "run"):
            raise ValueError(f"Plugin {data['name']} does not have a run function")

        data["run"] = module.run

        return self
