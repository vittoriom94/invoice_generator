import os

PASSWORD = os.getenv("PASSWORD")
INVOICE_FOLDER = os.getenv("INVOICE_FOLDER")

MONTHLY_SALARY = float(os.getenv("SALARY", "1000"))


WKHTMLTOPDF_PATH = os.getenv("WKHTMLTOPDF_PATH", "./wkhtmltopdf/windows/bin/wkhtmltopdf.exe")