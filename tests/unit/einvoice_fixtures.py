"""Fake data for e-invoice tests. None of these identifiers belong to anyone."""

from models.einvoice import EInvoiceSettings


def complete_settings(**overrides) -> EInvoiceSettings:
    values = dict(
        supplier_vat_number="01234567890",
        supplier_tax_code="RSSMRA80A01H703X",
        supplier_first_name="Mario",
        supplier_last_name="Rossi",
        supplier_address="Via Roma 1",
        supplier_zip="00100",
        supplier_city="Roma",
        supplier_province="RM",
        supplier_email="mario@example.com",
        client_name="Acme Corp",
        client_vat_country="US",
        client_vat_code="123456789",
        client_address="1 Main Street",
        client_city="New York",
        client_country="US",
        bank_name="Banca Esempio",
        iban="IT60X0542811101000000123456",
        next_number=12,
        next_number_year=2026,
    )
    values.update(overrides)
    return EInvoiceSettings(**values)

