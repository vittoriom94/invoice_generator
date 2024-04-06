import base64
import datetime
import imaplib
import os
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import protected_data


def send_email(filename: str, additional_attachments: list[bytes] | None = None):
    print(f"Sending email for {filename}")
    month = datetime.date.today().strftime("%B")
    text = \
        f"""
Hello,

here is my invoice for {month}.

Best,
{protected_data.EMPLOYEE_FULL_NAME}
"""

    with open(filename, "rb") as attachment:
        # Add the attachment to the message
        part = MIMEBase("application", "octet-stream")
        part.set_payload(attachment.read())
    encoders.encode_base64(part)
    part.add_header(
        "Content-Disposition",
        f"attachment; filename= {os.path.basename(filename)}",
    )

    sender = protected_data.EMPLOYEE_EMAIL
    recipients = [protected_data.EMPLOYER_EMAIL]
    msg = MIMEMultipart()
    msg['Subject'] = f"Invoice for {month}"
    msg['From'] = sender
    msg['To'] = ", ".join(recipients)
    html_part = MIMEText(text)
    msg.attach(html_part)
    msg.attach(part)

    # Add any additional attachemnts for reimbursments
    if additional_attachments is not None:
        for attachment in additional_attachments:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(attachment)
            encoders.encode_base64(part)
            part.add_header(
                "Content-Disposition",
                f"attachment; filename= {os.path.basename(filename)}",
            )
            msg.attach(part)

    server = imaplib.IMAP4_SSL('imap.gmail.com')
    server.login(protected_data.EMPLOYEE_EMAIL, base64.b64decode(protected_data.EMAIL_PASSWORD).decode())
    server.append("[Gmail]/Drafts", '', imaplib.Time2Internaldate(datetime.datetime.now(tz=datetime.timezone.utc)), msg.as_string().encode())
    server.logout()