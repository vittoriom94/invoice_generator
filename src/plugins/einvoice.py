"""Save an Italian e-invoice (FatturaPA XML) draft for every generated invoice.

The draft appears on /einvoices, where it can be downloaded, checked with Aruba (dry run only)
and marked as sent once you have sent it yourself from the Aruba panel. This plugin never sends
anything and does not add the XML to `files`, so the email plugin does not attach it.

config.yml:
  - name: "einvoice"
    order: 3
    enabled: true
    config: {}
"""

import logging

import einvoice_service
import invoice_generator
from models.config import FileWithNameInterface, PluginConfig
from models.requests import InvoicePostData

logger = logging.getLogger(__name__)


async def run(
    plugin_config: PluginConfig,
    invoice: InvoicePostData,
    pdf_bytes: bytes,
    invoice_filename: str,
    files: list[FileWithNameInterface],
):
    try:
        invoice_date, start, end, salary = invoice_generator.invoice_period_and_salary(
            invoice.startDate, invoice.endDate, invoice.currentDate
        )
        reimbursements = [
            (r.name if not r.additional_info else f"{r.name} - {r.additional_info}", round(r.amount, 2))
            for r in invoice.reimbursements
        ]
        draft_id = einvoice_service.create_or_update_draft(
            invoice_date, start, end, salary, reimbursements, pdf_bytes, invoice_filename
        )
        logger.info("E-invoice draft %s saved for %s - %s", draft_id, start, end)
    except Exception:
        # Never block the PDF or the email because the e-invoice could not be drafted.
        logger.exception("Could not save the e-invoice draft")
