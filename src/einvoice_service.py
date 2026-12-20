"""Create and rebuild e-invoice drafts. Used by the `einvoice` plugin and the /einvoices pages.

A draft is an XML file kept in this app's database. Nothing here talks to Aruba or SdI: sending
stays a manual step in the Aruba panel.
"""

import datetime
import re
from decimal import Decimal

import db
import fatturapa
import storage
from config import ConfigMissing, get_config
from models.einvoice import EInvoiceSettings

COUNTRY_CODES = {"usa": "US", "united states": "US", "us": "US", "italy": "IT", "italia": "IT", "it": "IT"}


def _country(value: str, fallback: str) -> str:
    value = (value or "").strip()
    if re.fullmatch(r"[A-Za-z]{2}", value):
        return value.upper()
    return COUNTRY_CODES.get(value.lower(), fallback)


def settings_from_config() -> EInvoiceSettings:
    """First-time defaults, prefilled from the general settings where the fields line up."""
    try:
        cfg = get_config()
    except ConfigMissing:
        return EInvoiceSettings()
    employee, employer = cfg.employee, cfg.employer
    vat = re.sub(r"^IT", "", employee.vat_number.replace(" ", "").upper())
    account = employee.bank.account.replace(" ", "").upper()
    province = employee.address.state.strip().upper()
    return EInvoiceSettings(
        supplier_vat_number=vat if re.fullmatch(r"[0-9A-Z]{0,28}", vat) else "",
        supplier_first_name=employee.name,
        supplier_last_name=employee.surname,
        supplier_address=employee.address.street,
        supplier_zip=employee.address.zip_code if re.fullmatch(r"\d{5}", employee.address.zip_code) else "",
        supplier_city=employee.address.city,
        supplier_province=province if re.fullmatch(r"[A-Z]{2}", province) else "",
        supplier_country=_country(employee.address.country, "IT"),
        supplier_email=employee.email,
        client_name=employer.company,
        client_address=employer.address.street,
        client_city=employer.address.city,
        client_country=_country(employer.address.country, "US"),
        client_vat_country=_country(employer.address.country, "US"),
        bank_name=employee.bank.name,
        iban=account if re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", account) else "",
    )


def current_settings() -> tuple[EInvoiceSettings, bool]:
    """(settings, saved): saved is False until the settings page has been saved once."""
    saved = storage.get_einvoice_settings()
    return (saved, True) if saved else (settings_from_config(), False)


def _extra_issues(saved: bool) -> list[str]:
    issues = []
    if not saved:
        issues.append("E-invoice settings were never saved: check them on the Settings page, then rebuild")
    try:
        currency = get_config().default_currency
    except ConfigMissing:
        currency = "EUR"
    if currency != "EUR":
        issues.append(f"Amounts are in {currency}; an Italian e-invoice must be in EUR")
    return issues


def _build(settings: EInvoiceSettings, saved: bool, *, year, number, invoice_date, period_start,
           period_end, salary, reimbursements, pdf, pdf_filename) -> fatturapa.BuildResult:
    result = fatturapa.build(
        settings,
        fatturapa.InvoiceInput(
            year=year, number=number, invoice_date=invoice_date, period_start=period_start,
            period_end=period_end, salary=Decimal(str(salary)),
            reimbursements=[(name, Decimal(str(amount))) for name, amount in reimbursements],
            pdf=pdf, pdf_filename=pdf_filename,
        ),
    )
    result.issues = _extra_issues(saved) + result.issues
    return result


def create_or_update_draft(
    invoice_date: datetime.date,
    period_start: datetime.date,
    period_end: datetime.date,
    salary: float,
    reimbursements: list[tuple[str, float]],
    pdf: bytes | None = None,
    pdf_filename: str | None = None,
) -> int:
    """Save the e-invoice for this period as a draft and return its id.

    Regenerating the same period while its draft is unsent overwrites that draft and keeps its
    number, so retries do not burn invoice numbers.
    """
    settings, saved = current_settings()
    open_draft = storage.find_open_draft(period_start, period_end)

    with db.session() as s:
        if open_draft:
            year, number = open_draft.year, open_draft.number
        else:
            year = invoice_date.year
            # Before the settings are saved, take the next free number without moving the counter.
            number = storage.reserve_number(s, settings, year) if saved else storage.next_free_number(s, settings, year)

        result = _build(settings, saved, year=year, number=number, invoice_date=invoice_date,
                        period_start=period_start, period_end=period_end, salary=salary,
                        reimbursements=reimbursements, pdf=pdf, pdf_filename=pdf_filename)
        fields = dict(
            year=year, number=number, display_number=result.display_number,
            period_start=period_start, period_end=period_end, invoice_date=invoice_date,
            total=result.total, salary=fatturapa.money(salary),
            reimbursements=[[name, float(amount)] for name, amount in reimbursements],
            pdf=pdf, pdf_filename=pdf_filename, filename=result.filename, xml=result.xml,
            issues=result.issues,
        )
        if open_draft:
            storage.update_draft(open_draft.id, s, check_result=None, **fields)
            return open_draft.id
        return storage.insert_draft(s, **fields)


def rebuild_draft(draft_id: int) -> bool:
    """Rebuild a draft's XML from its saved inputs and the current settings."""
    draft = storage.get_draft(draft_id)
    if draft is None or draft.status != "draft":
        return False
    settings, saved = current_settings()
    result = _build(
        settings, saved, year=draft.year, number=draft.number, invoice_date=draft.invoice_date,
        period_start=draft.period_start, period_end=draft.period_end, salary=draft.salary,
        reimbursements=[tuple(r) for r in draft.reimbursements], pdf=draft.pdf, pdf_filename=draft.pdf_filename,
    )
    storage.update_draft(
        draft_id, display_number=result.display_number, total=result.total,
        filename=result.filename, xml=result.xml, issues=result.issues, check_result=None,
    )
    return True
