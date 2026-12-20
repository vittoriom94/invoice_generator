import importlib
import typing
from typing import Callable

from pydantic import BaseModel, ConfigDict, model_validator

from models.requests import InvoicePostData


class FileWithNameInterface(typing.Protocol):
    filename: str
    data: bytes

    def __init__(self, filename: str, data: bytes):
        self.filename = filename
        self.data = data

    async def read(self) -> bytes:
        return self.data


class PluginConfig(BaseModel):
    class Config:
        extra = "allow"


class EmailConfig(PluginConfig):
    send: bool
    recipient: str
    # The password is stored encrypted, see vault.py ("email_password").


class ReimbursementFormConfig(PluginConfig):
    pdf_path: str


class Plugin(BaseModel):
    name: str
    enabled: bool
    config: PluginConfig
    order: int = 0

    run: Callable[
        [PluginConfig, InvoicePostData, bytes, str, list[FileWithNameInterface]],
        typing.Awaitable[None],
    ]

    @model_validator(mode="before")
    @classmethod
    def validate_run(cls, data: typing.Any):
        if "name" not in data:
            raise ValueError("Plugin name is required")

        try:
            module = importlib.import_module(f"src.plugins.{data['name']}")
        except ModuleNotFoundError:
            raise ValueError(f"Plugin {data['name']} not found")

        if not hasattr(module, "run"):
            raise ValueError(f"Plugin {data['name']} does not have a run function")

        data["run"] = module.run
        return data


class Address(BaseModel):
    # YAML reads unquoted 12345 as a number; accept it as text.
    model_config = ConfigDict(coerce_numbers_to_str=True)

    street: str
    city: str
    zip_code: str
    state: str
    country: str


class Bank(BaseModel):
    # YAML reads unquoted 12345 as a number; accept it as text.
    model_config = ConfigDict(coerce_numbers_to_str=True)

    name: str
    account: str
    routing: str


class Employee(BaseModel):
    # YAML reads unquoted 12345 as a number; accept it as text.
    model_config = ConfigDict(coerce_numbers_to_str=True)

    name: str
    surname: str
    address: Address
    email: str
    phone: str
    bank: Bank
    vat_number: str


class Employer(BaseModel):
    # YAML reads unquoted 12345 as a number; accept it as text.
    model_config = ConfigDict(coerce_numbers_to_str=True)

    name: str
    company: str
    address: Address


class Config(BaseModel):
    default_currency: str
    default_invoice_amount: float

    employee: Employee
    employer: Employer

    plugins: list[Plugin]
