import calendar
import datetime

import pdfkit
from jinja2 import Environment, FileSystemLoader

import protected_data
from constants import WKHTMLTOPDF_PATH, MONTHLY_SALARY
from models import Reimbursement, DEFAULT_CURRENCY_ENUM


def generate_invoice(start_date: datetime.date | None = None, end_date: datetime.date | None = None,
                     current_date: datetime.date | None = None, reimbursements: list[Reimbursement] | None = None) -> tuple[bytes, str]:
    if reimbursements is None:
        reimbursements = []
    invoice_id, rendered_template = generate_invoice_html(start_date, end_date, current_date, reimbursements)

    return generate_pdf(invoice_id, rendered_template)


def generate_invoice_html(start_date, end_date, current_date, reimbursements: list[Reimbursement]):
    current_date = current_date or datetime.date.today()
    invoice_start = start_date or datetime.date(current_date.year, current_date.month, 1)
    invoice_end = end_date or datetime.date(current_date.year, current_date.month,
                                            calendar.monthrange(current_date.year, current_date.month)[1])
    if invoice_start > invoice_end:
        raise ValueError(f"Start date is after end date! ({start_date=}, {end_date=})")
    if invoice_start.month != invoice_end.month:
        raise ValueError(f"Start date and end date are not in the same month! ({start_date=}, {end_date=})")
    salary = round(MONTHLY_SALARY * (invoice_end.day - invoice_start.day + 1) /
                   calendar.monthrange(current_date.year, current_date.month)[1], 2)
    invoice_id = current_date.strftime("%Y%m%d")
    env = Environment(loader=FileSystemLoader('./templates'))
    template = env.get_template('template.html')
    total = sum([reimbursement.amount for reimbursement in reimbursements]) + salary
    context = dict(
        invoice_id=invoice_id,
        invoice_date=current_date.strftime("%m/%d/%Y"),
        total=str("{:.2f}").format(total),
        salary=str("{:.2f}").format(salary),
        start_date=invoice_start.strftime("%m/%d/%Y"),
        end_date=invoice_end.strftime("%m/%d/%Y"),
        reimbursements=reimbursements,
        employee_full_name=protected_data.EMPLOYEE_FULL_NAME,
        employee_email=protected_data.EMPLOYEE_EMAIL,
        employee_address=protected_data.EMPLOYEE_ADDRESS,
        employee_address_second_line=protected_data.EMPLOYEE_ADDRESS_SECOND_LINE,
        employee_vat_number=protected_data.EMPLOYEE_VAT_NUMBER,
        employee_country=protected_data.EMPLOYEE_COUNTRY,
        employee_bank_name=protected_data.EMPLOYEE_BANK_NAME,
        employee_bank_iban=protected_data.EMPLOYEE_BANK_IBAN,
        employee_bank_bic=protected_data.EMPLOYEE_BANK_BIC,
        employer_company=protected_data.EMPLOYER_COMPANY,
        employer_name=protected_data.EMPLOYER_NAME,
        employer_address=protected_data.EMPLOYER_ADDRESS,
        employer_address_second_line=protected_data.EMPLOYER_ADDRESS_SECOND_LINE,
        currency=DEFAULT_CURRENCY_ENUM.value
    )
    # Render the template with the context
    rendered_template = template.render(context)
    return invoice_id, rendered_template


def generate_pdf(invoice_id, rendered_template):
    # Print the rendered template
    options = {
        'page-size': 'Letter',
        'margin-top': '0.75in',
        'margin-right': '0.75in',
        'margin-bottom': '0.75in',
        'margin-left': '0.75in',
        'encoding': "UTF-8",
    }
    filename = f"Invoice_{protected_data.EMPLOYEE_FULL_NAME.replace(' ', '_')}_{invoice_id}.pdf"

    pdf_data = pdfkit.from_string(
        rendered_template,
        options=options,
        configuration=pdfkit.configuration(
            wkhtmltopdf=WKHTMLTOPDF_PATH
        )
    )
    return pdf_data, filename



def load_on_fiscozen(filename):
    # Create invoice
    #   Get customer AmpControl
    #   Set date and amount
    #   Add attachment
    #   Set payment method
    # Convert to electronic invoice
    # Send (?)
    ...
