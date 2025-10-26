import os
import yaml


WKHTMLTOPDF_PATH = os.getenv(
    "WKHTMLTOPDF_PATH", "../wkhtmltopdf/windows/bin/wkhtmltopdf.exe"
)
CONFIG_PATH = os.getenv("CONFIG_PATH", "../config.yml")

with open(CONFIG_PATH, "r") as ymlfile:
    CONFIG = yaml.load(ymlfile, Loader=yaml.FullLoader)
