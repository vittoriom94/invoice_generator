"""Settings for Italian e-invoices (FatturaPA), editable from the /settings page.

Defaults hold only the generic codes this app's invoices use (forfettario regime, a service to a
non-EU client). Personal data such as VAT number, codice fiscale, address and IBAN start empty or
are prefilled from config.yml, and live only in the database, never in the repository.
"""

import datetime

from pydantic import BaseModel, Field, field_validator

ARUBA_TRANSMITTER_ID = "01879020517"  # Aruba PEC S.p.A., required as IdTrasmittente by Aruba's API


class EInvoiceSettings(BaseModel):
    # Fornitore (you)
    supplier_vat_country: str = Field("IT", pattern=r"^[A-Z]{2}$")
    supplier_vat_number: str = Field("", pattern=r"^[0-9A-Za-z]{0,28}$")
    supplier_tax_code: str = Field("", pattern=r"^([A-Z0-9]{11,16})?$")
    supplier_first_name: str = ""
    supplier_last_name: str = ""
    supplier_address: str = ""
    supplier_zip: str = Field("", pattern=r"^(\d{5})?$")
    supplier_city: str = ""
    supplier_province: str = Field("", pattern=r"^([A-Z]{2})?$")
    supplier_country: str = Field("IT", pattern=r"^[A-Z]{2}$")
    supplier_email: str = ""
    tax_regime: str = Field("RF19", pattern=r"^RF\d{2}$")

    # Cliente
    client_name: str = ""
    client_vat_country: str = Field("US", pattern=r"^[A-Z]{2}$")
    client_vat_code: str = Field("", pattern=r"^[0-9A-Za-z]{0,28}$")
    client_address: str = ""
    client_zip: str = Field("00000", pattern=r"^\d{5}$")
    client_city: str = ""
    client_province: str = Field("", pattern=r"^([A-Z]{2})?$")
    client_country: str = Field("US", pattern=r"^[A-Z]{2}$")
    recipient_code: str = Field("XXXXXXX", pattern=r"^[A-Z0-9]{7}$")

    # Documento
    transmitter_id: str = Field(ARUBA_TRANSMITTER_ID, pattern=r"^\d{11}$")
    document_type: str = Field("TD01", pattern=r"^TD\d{2}$")
    number_format: str = "FPR {number}/{yy}"
    next_number: int = Field(1, ge=1)
    next_number_year: int = Field(default_factory=lambda: datetime.date.today().year, ge=2000, le=2100)
    line_description: str = "IT Consulting {start} {end}"
    vat_nature: str = Field("N2.1", pattern=r"^N\d(\.\d)?$")
    vat_reference: str = Field(
        "Non soggette ad IVA ai sensi degli artt. Da 7 a 7-septies del DPR 633/72", max_length=100
    )
    reimbursement_vat_nature: str = Field("N2.1", pattern=r"^N\d(\.\d)?$")
    causale: str = Field(
        "Operazione non soggetta a ritenuta alla fonte a titolo di acconto ai sensi dell'articolo 1, "
        "comma 67, l. n. 190 del 2014 e successive modificazioni",
        max_length=200,
    )
    other_data_type: str = Field("", max_length=10)  # AltriDatiGestionali/TipoDato, e.g. INVCONT
    stamp_duty: bool = False
    stamp_duty_amount: float = Field(2.00, ge=0)
    attach_pdf: bool = False

    # Pagamento
    payment_terms: str = Field("TP02", pattern=r"^TP0[1-3]$")
    payment_method: str = Field("MP05", pattern=r"^MP\d{2}$")
    payment_due_days: int = Field(0, ge=0, le=365)
    bank_name: str = ""
    iban: str = Field("", pattern=r"^([A-Z]{2}\d{2}[A-Z0-9]{11,30})?$")
    bic: str = Field("", pattern=r"^([A-Z0-9]{8}([A-Z0-9]{3})?)?$")

    @field_validator(
        "supplier_vat_country", "supplier_tax_code", "supplier_province", "supplier_country",
        "client_vat_country", "client_province", "client_country", "recipient_code", "iban", "bic",
        mode="before",
    )
    @classmethod
    def _upper_no_spaces(cls, value):
        return value.replace(" ", "").upper() if isinstance(value, str) else value

    @field_validator("number_format")
    @classmethod
    def _number_format_has_number(cls, value: str) -> str:
        if "{number}" not in value:
            raise ValueError("must contain {number}")
        return value

    def missing_fields(self) -> list[str]:
        """Fields SdI requires that are still empty."""
        required = {
            "supplier_vat_number": "Your VAT number (P.IVA)",
            "supplier_tax_code": "Your codice fiscale",
            "supplier_first_name": "Your first name",
            "supplier_last_name": "Your last name",
            "supplier_address": "Your address",
            "supplier_zip": "Your CAP",
            "supplier_city": "Your city",
            "client_name": "Client name",
            "client_vat_code": "Client tax ID",
            "client_address": "Client address",
            "client_city": "Client city",
        }
        missing = [label for field, label in required.items() if not getattr(self, field).strip()]
        if self.supplier_vat_country == "IT" and self.supplier_vat_number and not (
            len(self.supplier_vat_number) == 11 and self.supplier_vat_number.isdigit()
        ):
            missing.append("Your P.IVA must be 11 digits")
        if self.payment_method == "MP05" and not self.iban:
            missing.append("IBAN (needed for bank transfer)")
        return missing
