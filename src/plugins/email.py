import datetime
import imaplib
import os
import smtplib
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import vault
from config import get_config
from models.config import EmailConfig, FileWithNameInterface
from models.requests import InvoicePostData


async def run(
    plugin_config: EmailConfig,
    invoice: InvoicePostData,
    pdf_bytes: bytes,
    invoice_filename: str,
    files: list[FileWithNameInterface],
):
    month = datetime.date.today().strftime("%B")
    text = f"""
Hello,

here is my invoice for {month}.

Best,
{get_config().employee.name}
"""

    # Add the attachment to the message
    part = MIMEBase("application", "octet-stream")
    part.set_payload(pdf_bytes)
    encoders.encode_base64(part)
    part.add_header(
        "Content-Disposition",
        f"attachment; filename= {os.path.basename(invoice_filename)}",
    )

    sender = get_config().employee.email
    recipients = [plugin_config.recipient]
    msg = MIMEMultipart()
    msg["Subject"] = f"Invoice for {month}"
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    html_part = MIMEText(text)
    msg.attach(html_part)
    msg.attach(part)

    # Add any additional attachemnts for reimbursments
    for attachment in files:
        part = MIMEBase("application", "octet-stream")
        part.set_payload(await attachment.read())
        encoders.encode_base64(part)
        part.add_header(
            "Content-Disposition",
            f"attachment; filename= {os.path.basename(attachment.filename)}",
        )
        msg.attach(part)

    should_send = plugin_config.send
    if should_send:
        _send_email(msg)
    else:
        _create_draft(msg)


def _password() -> str:
    password = vault.get_secret("email_password")
    if not password:
        raise RuntimeError("No email password stored: set it on the Settings page")
    return password


def _create_draft(msg: MIMEMultipart):
    password = _password()
    imap_server = imaplib.IMAP4_SSL("imap.gmail.com")
    imap_server.login(get_config().employee.email, password)

    imap_server.append(
        "[Gmail]/Drafts",
        "",
        imaplib.Time2Internaldate(datetime.datetime.now(tz=datetime.timezone.utc)),
        msg.as_string().encode(),
    )

    imap_server.logout()


def _send_email(msg: MIMEMultipart):
    password = _password()
    smtp_server = smtplib.SMTP_SSL("smtp.gmail.com", 465)
    smtp_server.login(get_config().employee.email, password)
    smtp_server.send_message(msg)
    smtp_server.quit()
