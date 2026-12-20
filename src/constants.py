import os

WKHTMLTOPDF_PATH = os.getenv(
    "WKHTMLTOPDF_PATH", "../wkhtmltopdf/windows/bin/wkhtmltopdf.exe"
)
# Only read once, on the first start with an empty database (see config.import_config_file).
CONFIG_PATH = os.getenv("CONFIG_PATH", "../config.yml")
