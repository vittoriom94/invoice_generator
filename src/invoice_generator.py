import calendar
import datetime

import pdfkit
from jinja2 import Environment, FileSystemLoader

from constants import WKHTMLTOPDF_PATH
from config import get_config
from models.requests import Reimbursement


def generate_invoice(
    start_date: datetime.date | None = None,
    end_date: datetime.date | None = None,
    current_date: datetime.date | None = None,
    reimbursements: list[Reimbursement] | None = None,
) -> tuple[bytes, str]:
    if reimbursements is None:
        reimbursements = []
    invoice_id, rendered_template = generate_invoice_html(
        start_date, end_date, current_date, reimbursements
    )

    return generate_pdf(invoice_id, rendered_template)


def invoice_period_and_salary(
    start_date: datetime.date | None,
    end_date: datetime.date | None,
    current_date: datetime.date | None,
) -> tuple[datetime.date, datetime.date, datetime.date, float]:
    """Resolve the invoice date and period (defaults: today, its month) and the pro-rated amount.

    Shared by the PDF and the e-invoice so both always show the same figures.
    """
    current_date = current_date or datetime.date.today()
    invoice_start = start_date or datetime.date(
        current_date.year, current_date.month, 1
    )
    invoice_end = end_date or datetime.date(
        current_date.year,
        current_date.month,
        calendar.monthrange(current_date.year, current_date.month)[1],
    )
    if invoice_start > invoice_end:
        raise ValueError(f"Start date is after end date! ({start_date=}, {end_date=})")
    if invoice_start.month != invoice_end.month:
        raise ValueError(
            f"Start date and end date are not in the same month! ({start_date=}, {end_date=})"
        )
    salary = round(
        get_config().default_invoice_amount
        * (invoice_end.day - invoice_start.day + 1)
        / calendar.monthrange(current_date.year, current_date.month)[1],
        2,
    )
    return current_date, invoice_start, invoice_end, salary


def generate_invoice_html(
    start_date, end_date, current_date, reimbursements: list[Reimbursement]
):
    current_date, invoice_start, invoice_end, salary = invoice_period_and_salary(
        start_date, end_date, current_date
    )
    invoice_id = current_date.strftime("%Y%m%d")
    env = Environment(loader=FileSystemLoader("../templates"))
    template = env.get_template("template.html")
    total = sum([reimbursement.amount for reimbursement in reimbursements]) + salary
    context = dict(
        invoice_id=invoice_id,
        invoice_date=current_date.strftime("%m/%d/%Y"),
        total=str("{:.2f}").format(total),
        salary=str("{:.2f}").format(salary),
        start_date=invoice_start.strftime("%m/%d/%Y"),
        end_date=invoice_end.strftime("%m/%d/%Y"),
        reimbursements=reimbursements,
        employee_full_name=get_config().employee.name
        + " "
        + get_config().employee.surname,
        employee_email=get_config().employee.email,
        employee_address=get_config().employee.address.street,
        employee_address_second_line=get_config().employee.address.zip_code
        + ", "
        + get_config().employee.address.city
        + ", "
        + get_config().employee.address.state
        + ", "
        + get_config().employee.address.country,
        employee_vat_number=get_config().employee.vat_number,
        employee_country=get_config().employee.address.country,
        employee_bank_name=get_config().employee.bank.name,
        employee_bank_iban=get_config().employee.bank.account,
        employee_bank_bic=get_config().employee.bank.routing,
        employer_company=get_config().employer.company,
        employer_name=get_config().employer.name,
        employer_address=get_config().employer.address.street,
        employer_address_second_line=get_config().employer.address.zip_code
        + ", "
        + get_config().employer.address.city
        + ", "
        + get_config().employer.address.state
        + ", "
        + get_config().employer.address.country,
        currency=get_config().default_currency,
    )
    # Render the template with the context
    rendered_template = template.render(context)
    return invoice_id, rendered_template


def generate_pdf(invoice_id, rendered_template):
    # Print the rendered template
    options = {
        "page-size": "Letter",
        "margin-top": "0.75in",
        "margin-right": "0.75in",
        "margin-bottom": "0.75in",
        "margin-left": "0.75in",
        "encoding": "UTF-8",
    }
    filename = f"Invoice_{get_config().employee.name}_{get_config().employee.surname}_{invoice_id}.pdf"

    pdf_data = pdfkit.from_string(
        rendered_template,
        options=options,
        configuration=pdfkit.configuration(wkhtmltopdf=WKHTMLTOPDF_PATH),
    )
    return pdf_data, filename
