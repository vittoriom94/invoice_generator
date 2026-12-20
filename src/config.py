"""App configuration: stored in the database and edited on /settings.

The "config" settings document holds what config.yml used to: you, the employer, the bank, invoice
defaults and plugins. Passwords are not in it: they are encrypted separately (vault.py).

On the first start with an empty database, the app imports config.yml once (import_config_file),
together with the email and Aruba passwords from the old environment variables. After that the
file is ignored.
"""

import base64
import binascii
import logging
import os
from typing import TYPE_CHECKING

import yaml

import storage
import vault
from constants import CONFIG_PATH

if TYPE_CHECKING:
    from models.config import Config

logger = logging.getLogger(__name__)

CONFIG_KEY = "config"
ARUBA_KEY = "aruba"
ARUBA_ENVIRONMENTS = ("production", "demo")
KNOWN_PLUGINS = ("reimbursement_form", "email", "einvoice")


class ConfigMissing(Exception):
    pass


_config = None


def blank_config() -> dict:
    """What a new install starts from: every field present, nothing filled in, plugins off."""
    address = {"street": "", "city": "", "zip_code": "", "state": "", "country": ""}
    return {
        "default_currency": "EUR",
        "default_invoice_amount": 0,
        "employee": {"name": "", "surname": "", "email": "", "phone": "", "vat_number": "",
                     "address": dict(address), "bank": {"name": "", "account": "", "routing": ""}},
        "employer": {"name": "", "company": "", "address": dict(address)},
        "plugins": [
            {"name": "reimbursement_form", "order": 1, "enabled": False,
             "config": {"pdf_path": "reimbursement_form.pdf"}},
            {"name": "email", "order": 2, "enabled": False, "config": {"send": False, "recipient": ""}},
            {"name": "einvoice", "order": 3, "enabled": False, "config": {}},
        ],
    }


def get_config() -> Config:
    global _config
    if _config is None:
        from models.config import Config

        data = storage.get_setting(CONFIG_KEY)
        if data is None:
            raise ConfigMissing("The app has no configuration yet: fill in the Settings page")
        _config = Config.model_validate(data)
    return _config


def config_data() -> tuple[dict, bool]:
    """(data, saved): the stored config document, or a blank one if there is none yet."""
    data = storage.get_setting(CONFIG_KEY)
    return (data, True) if data is not None else (blank_config(), False)


def _dump(config: Config) -> dict:
    data = config.model_dump(mode="json", exclude={"plugins": {"__all__": {"run"}}})
    return data


def save_config_data(data: dict) -> Config:
    """Validate and store the whole document. Raises pydantic.ValidationError if it is invalid."""
    from models.config import Config

    config = Config.model_validate(data)
    storage.save_setting(CONFIG_KEY, _dump(config))
    reset()
    return config


def reset():
    global _config
    _config = None


# ---------- Aruba (username and environment; the password is in the vault) ----------


def aruba_settings() -> dict:
    return {"username": "", "environment": "production", **(storage.get_setting(ARUBA_KEY) or {})}


def save_aruba_settings(username: str, environment: str):
    if environment not in ARUBA_ENVIRONMENTS:
        raise ValueError(f"Aruba environment must be one of {', '.join(ARUBA_ENVIRONMENTS)}")
    storage.save_setting(ARUBA_KEY, {"username": username.strip(), "environment": environment})


# ---------- one-time import of config.yml ----------


def _store_secret(name: str, value: str, notes: list[str]):
    problem = vault.problem()
    if problem:
        notes.append(f"{vault.SECRETS[name]} not imported ({problem}); enter it on Settings")
        return
    vault.set_secret(name, value)
    notes.append(f"{vault.SECRETS[name]} imported, encrypted")


def import_config_file(path: str | None = None) -> list[str]:
    """Import config.yml and the old password variables if the database has no config yet.

    Returns what happened, for the log. Does nothing once a config is stored.
    """
    if storage.get_setting(CONFIG_KEY) is not None:
        return []
    path = path or CONFIG_PATH
    if not os.path.exists(path):
        return [f"No configuration stored and no {path} to import: fill in the Settings page"]

    with open(path, encoding="utf-8") as file:
        data = yaml.safe_load(file) or {}
    notes: list[str] = []
    passwords: dict[str, str] = {}

    for plugin in data.get("plugins") or []:
        plugin_config = plugin.get("config") or {}
        env_name = plugin_config.pop("email_password_secret", None)
        if plugin.get("name") != "email" or not env_name:
            continue
        if not os.getenv(env_name):
            notes.append(f"Email password not imported: {env_name} is not set; enter it on Settings")
            continue
        try:
            passwords["email_password"] = base64.b64decode(os.environ[env_name]).decode()
        except (binascii.Error, UnicodeDecodeError):
            notes.append(f"{env_name} is not base64 as the old email plugin expected; enter it on Settings")

    from pydantic import ValidationError

    try:
        save_config_data(data)
    except ValidationError as exc:
        return [f"{path} was not imported, it is not a valid configuration: {exc}"]
    notes.insert(0, f"Imported {path} into the database; the file is no longer read")

    if os.getenv("ARUBA_USERNAME") and storage.get_setting(ARUBA_KEY) is None:
        environment = os.getenv("ARUBA_ENVIRONMENT", "production").strip().lower()
        save_aruba_settings(os.environ["ARUBA_USERNAME"],
                            environment if environment in ARUBA_ENVIRONMENTS else "production")
        notes.append("Aruba username imported")
        if os.getenv("ARUBA_PASSWORD"):
            passwords["aruba_password"] = os.environ["ARUBA_PASSWORD"]

    for name, value in passwords.items():
        _store_secret(name, value, notes)
    return notes


def startup():
    """Run on app start: migrate the database, then import config.yml if it is still empty."""
    import db

    db.migrate()
    for note in import_config_file():
        logger.warning(note)
