import pymupdf

import datetime

from config import get_config
from models.config import FileWithNameInterface, ReimbursementFormConfig
from models.requests import InvoicePostData

FONTSIZE = 10


async def run(
    config: ReimbursementFormConfig,
    invoice: InvoicePostData,
    pdf_bytes: bytes,
    invoice_filename: str,
    files: list[FileWithNameInterface],
):
    """
    This plugin allows to fill out a reimbursement form PDF with the invoice data. This might be needed for bureaucratic
    reasons. The filled PDF is then attached to the email.

    Parameters:
    - config: The plugin configuration.
    - invoice: The invoice data.
    - pdf_bytes: The PDF as bytes.
    - files: Additional files to attach to the email.
    """
    if not invoice.reimbursements:
        return

    with pymupdf.open(config.pdf_path) as pdf:
        first_page = pdf[0]

        first_page.insert_text(
            (180, 170),
            get_config().employee.name + " " + get_config().employee.surname,
            fontsize=FONTSIZE,
            color=(0, 0, 0),
        )

        first_page.insert_text(
            (480, 170),
            datetime.datetime.now().strftime("%Y-%m-%d"),
            fontsize=FONTSIZE,
            color=(0, 0, 0),
        )

        first_page.insert_textbox(
            (60, 430, 550, 470),
            invoice.reason_for_reimbursements,
            fontsize=FONTSIZE,
            color=(0, 0, 0),
        )

        for i, reimbursement in enumerate(invoice.reimbursements):
            y = 220 + i * 15.5
            first_page.insert_text(
                (60, y),
                reimbursement.date.strftime("%m-%d-%Y"),
                fontsize=FONTSIZE,
                color=(0, 0, 0),
            )
            first_page.insert_text(
                (170, y), reimbursement.name, fontsize=FONTSIZE, color=(0, 0, 0)
            )
            first_page.insert_text(
                (330, y),
                str("{:.2f}").format(reimbursement.amount) + reimbursement.currency,
                fontsize=FONTSIZE,
                color=(0, 0, 0),
            )
            first_page.insert_text(
                (410, y),
                reimbursement.additional_info,
                fontsize=FONTSIZE,
                color=(0, 0, 0),
            )

        # add total amount
        total_amount = sum(
            reimbursement.amount for reimbursement in invoice.reimbursements
        )
        first_page.insert_text(
            (330, 392),
            str("{:.2f}").format(total_amount),
            fontsize=FONTSIZE,
            color=(0, 0, 0),
        )

        # save the filled PDF
        data = pdf.tobytes()
        files.append(
            FileWithNameInterface(filename="Reimbursement form.pdf", data=data)
        )
