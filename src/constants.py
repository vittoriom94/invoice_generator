import os
import yaml

MONTHLY_SALARY = float(os.getenv("SALARY", "1000"))


WKHTMLTOPDF_PATH = os.getenv("WKHTMLTOPDF_PATH", "../wkhtmltopdf/windows/bin/wkhtmltopdf.exe")

with open("../config.yml", "r") as ymlfile:
    CONFIG = yaml.load(ymlfile, Loader=yaml.FullLoader)

DEFAULT_CURRENCY = CONFIG["defaultCurrency"]
