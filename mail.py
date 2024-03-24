import base64
import datetime
import os
import smtplib
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import protected_data
from constants import PASSWORD


def send_email(filename):
    print(f"Sending email for {filename}")
    month = datetime.date.today().strftime("%B")
    text = \
        f"""
Hi,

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
    recipients = [protected_data.EMPLOYEE_EMAIL]
    msg = MIMEMultipart()
    msg['Subject'] = f"Invoice for {month}"
    msg['From'] = sender
    msg['To'] = ", ".join(recipients)
    html_part = MIMEText(text)
    msg.attach(html_part)
    msg.attach(part)

    smtp_server = smtplib.SMTP_SSL('smtp.gmail.com', 465)
    smtp_server.login(sender, base64.b64decode(PASSWORD).decode())
    smtp_server.sendmail(sender, recipients, msg.as_string())
    smtp_server.quit()
    print("Email sent.")