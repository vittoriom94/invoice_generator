"""Passwords stored in the database, encrypted with CONFIG_ENCRYPTION_KEY.

The key is the only secret the server needs in its environment (the ENV_FILE GitHub secret).
Make one with:
    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
If the key is lost or changed, stored passwords cannot be read: enter them again on Settings.

Values are never shown back on the site; pages only say whether one is set.
"""

import os

from cryptography.fernet import Fernet, InvalidToken

import db

KEY_ENV = "CONFIG_ENCRYPTION_KEY"

# name -> label on the Settings page
SECRETS = {
    "email_password": "Email password (Gmail app password)",
    "aruba_password": "Aruba password",
}


class VaultError(Exception):
    pass


def _fernet() -> Fernet:
    key = os.getenv(KEY_ENV, "").strip()
    if not key:
        raise VaultError(f"{KEY_ENV} is not set, so passwords cannot be stored or read")
    try:
        return Fernet(key)
    except ValueError as exc:
        raise VaultError(f"{KEY_ENV} is not a valid key: {exc}") from exc


def problem() -> str | None:
    """Why passwords cannot be used right now, or None if they can."""
    try:
        _fernet()
    except VaultError as exc:
        return str(exc)
    return None


def _check_name(name: str):
    if name not in SECRETS:
        raise ValueError(f"Unknown secret {name!r}")


def set_secret(name: str, value: str):
    _check_name(name)
    token = _fernet().encrypt(value.encode()).decode("ascii")
    with db.session() as s:
        row = s.get(db.Secret, name)
        if row:
            row.ciphertext = token
        else:
            s.add(db.Secret(name=name, ciphertext=token))


def get_secret(name: str) -> str | None:
    """The password, or None if none is stored. Raises VaultError if it cannot be decrypted."""
    _check_name(name)
    with db.session() as s:
        row = s.get(db.Secret, name)
        token = row.ciphertext if row else None
    if token is None:
        return None
    try:
        return _fernet().decrypt(token.encode("ascii")).decode()
    except InvalidToken as exc:
        raise VaultError(f"The stored {SECRETS[name].lower()} was encrypted with a different "
                         f"{KEY_ENV}: enter it again on Settings") from exc


def status(name: str) -> str:
    """set, not set, or unreadable (stored with another key, or no key to read it)."""
    if not is_set(name):
        return "not set"
    try:
        get_secret(name)
    except VaultError:
        return "unreadable"
    return "set"


def is_set(name: str) -> bool:
    _check_name(name)
    with db.session() as s:
        return s.get(db.Secret, name) is not None


def clear(name: str):
    _check_name(name)
    with db.session() as s:
        row = s.get(db.Secret, name)
        if row:
            s.delete(row)
