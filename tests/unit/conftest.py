import datetime
import sys
from unittest.mock import MagicMock

import pytest

from models.config import (
    Address,
    Bank,
    Employee,
    Employer,
    EmailConfig,
    ReimbursementFormConfig,
)
from models.requests import Reimbursement, InvoicePostData


@pytest.fixture(autouse=True)
def setup_mock_config():
    """Setup a mock configuration before tests"""
    mock_config_dict = {
        "default_currency": "USD",
        "default_invoice_amount": 5000.00,
        "employee": {
            "name": "John",
            "surname": "Doe",
            "address": {
                "street": "123 Main St",
                "city": "New York",
                "zip_code": "10001",
                "state": "NY",
                "country": "USA",
            },
            "email": "john.doe@example.com",
            "phone": "+1234567890",
            "bank": {
                "name": "Test Bank",
                "account": "US1234567890123456",
                "routing": "TESTBIC123",
            },
            "vat_number": "VAT123456",
        },
        "employer": {
            "name": "Jane Smith",
            "company": "Acme Corp",
            "address": {
                "street": "123 Main St",
                "city": "New York",
                "zip_code": "10001",
                "state": "NY",
                "country": "USA",
            },
        },
        "plugins": [],
    }

    # Patch constants.CONFIG before any src imports
    sys.modules["src.constants"] = MagicMock()
    sys.modules["src.constants"].CONFIG = mock_config_dict
    sys.modules["src.constants"].WKHTMLTOPDF_PATH = "/usr/bin/wkhtmltopdf"
    sys.modules["src.constants"].CONFIG_PATH = "../config.yml"
    yield


@pytest.fixture
def sample_address():
    """Fixture for a sample address"""
    return Address(
        street="123 Main St",
        city="New York",
        zip_code="10001",
        state="NY",
        country="USA",
    )


@pytest.fixture
def sample_bank():
    """Fixture for a sample bank"""
    return Bank(name="Test Bank", account="US1234567890123456", routing="TESTBIC123")


@pytest.fixture
def sample_employee(sample_address, sample_bank):
    """Fixture for a sample employee"""
    return Employee(
        name="John",
        surname="Doe",
        address=sample_address,
        email="john.doe@example.com",
        phone="+1234567890",
        bank=sample_bank,
        vat_number="VAT123456",
    )


@pytest.fixture
def sample_employer(sample_address):
    """Fixture for a sample employer"""
    return Employer(name="Jane Smith", company="Acme Corp", address=sample_address)


@pytest.fixture
def mock_email_plugin():
    """Fixture for a mock email plugin"""
    plugin = MagicMock()
    plugin.name = "email"
    plugin.enabled = True
    plugin.order = 1
    plugin.config = EmailConfig(send=False, recipient="employer@example.com")
    return plugin


@pytest.fixture
def mock_reimbursement_plugin():
    """Fixture for a mock reimbursement form plugin"""
    plugin = MagicMock()
    plugin.name = "reimbursement_form"
    plugin.enabled = True
    plugin.order = 2
    plugin.config = ReimbursementFormConfig(pdf_path="/path/to/form.pdf")
    return plugin


@pytest.fixture
def sample_config(
    sample_employee, sample_employer, mock_email_plugin, mock_reimbursement_plugin
):
    """Fixture for a sample configuration"""
    # We can't use the full Plugin model in tests because it tries to import modules
    # Instead, we'll use MagicMock for plugins
    config = MagicMock()
    config.default_currency = "USD"
    config.default_invoice_amount = 5000.00
    config.employee = sample_employee
    config.employer = sample_employer
    config.plugins = [mock_email_plugin, mock_reimbursement_plugin]
    return config


@pytest.fixture
def sample_reimbursement():
    """Fixture for a sample reimbursement"""
    return Reimbursement(
        name="Office Supplies",
        additional_info="Pens and paper",
        amount=50.00,
        currency="USD",
        date=datetime.date(2024, 1, 15),
        invoiced_to_employer=False,
        filename="receipt.pdf",
    )


@pytest.fixture
def sample_invoice_data(sample_reimbursement):
    """Fixture for sample invoice post data"""
    return InvoicePostData(
        startDate=datetime.date(2024, 1, 1),
        endDate=datetime.date(2024, 1, 31),
        reimbursements=[sample_reimbursement],
        reason_for_reimbursements="Monthly expenses",
        currentDate=datetime.date(2024, 1, 31),
    )


@pytest.fixture
def sample_invoice_data_no_reimbursements():
    """Fixture for invoice data without reimbursements"""
    return InvoicePostData(
        startDate=datetime.date(2024, 1, 1),
        endDate=datetime.date(2024, 1, 31),
        reimbursements=[],
        currentDate=datetime.date(2024, 1, 31),
    )


@pytest.fixture
def sample_pdf_bytes():
    """Fixture for sample PDF bytes"""
    return b"%PDF-1.4\nSample PDF content"


@pytest.fixture
def sample_invoice_filename():
    """Fixture for sample invoice filename"""
    return "Invoice_John_Doe_20240131.pdf"


@pytest.fixture(autouse=True)
def reset_config_singleton():
    """Reset the config singleton before each test"""
    import config

    config._config = None
    yield
    config._config = None


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    """A throwaway SQLite database with the migrations applied, and a fresh encryption key."""
    from cryptography.fernet import Fernet

    import config
    import db

    path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path.as_posix()}")
    monkeypatch.setenv("CONFIG_ENCRYPTION_KEY", Fernet.generate_key().decode())
    db.migrate()
    config.reset()
    yield path
    config.reset()
