"""Aruba Fatturazione Elettronica: CHECK an invoice without sending it.

Docs: https://fatturazioneelettronica.aruba.it/apidoc/v2/docs_EN.html

On purpose this module can only call /services/invoice/upload with dryRun=true ("the invoice will
go through the validation steps but will not be sent to SdI"). There is no function that sends an
invoice: sending stays a manual step in the Aruba panel.

Set on the Settings page: username and environment ("production" or "demo") in the database, the
password encrypted (vault.py). The API needs a Premium plan.
"""

import base64
import datetime
import time

import httpx

import config
import vault

HOSTS = {
    "production": ("https://auth.fatturazioneelettronica.aruba.it", "https://ws.fatturazioneelettronica.aruba.it"),
    "demo": ("https://demoauth.fatturazioneelettronica.aruba.it", "https://demows.fatturazioneelettronica.aruba.it"),
}
TIMEOUT = httpx.Timeout(30.0)

_token: dict = {}  # {"value", "expires_at", "environment", "username"}; sign-in is limited to once a minute


class ArubaError(Exception):
    pass


def environment() -> str:
    env = config.aruba_settings()["environment"]
    if env not in HOSTS:
        raise ArubaError(f"The Aruba environment must be one of {', '.join(HOSTS)}, not '{env}'")
    return env


def configured() -> bool:
    """Username saved, password stored and readable with the current key."""
    return bool(config.aruba_settings()["username"]) and vault.problem() is None and vault.is_set("aruba_password")


def _credentials() -> tuple[str, str]:
    username = config.aruba_settings()["username"]
    try:
        password = vault.get_secret("aruba_password")
    except vault.VaultError as exc:
        raise ArubaError(str(exc)) from exc
    if not username or not password:
        raise ArubaError("Set the Aruba username and password on the Settings page to check invoices")
    return username, password


def dry_run_payload(xml: bytes) -> dict:
    # dryRun must stay True: this app never sends invoices to SdI.
    return {"dataFile": base64.b64encode(xml).decode("ascii"), "dryRun": True}


async def _access_token(client: httpx.AsyncClient, env: str) -> str:
    username, password = _credentials()
    if (_token.get("environment"), _token.get("username")) == (env, username) and \
            _token.get("expires_at", 0) > time.time() + 60:
        return _token["value"]
    auth_host, _ = HOSTS[env]
    response = await client.post(
        f"{auth_host}/auth/signin",
        data={"grant_type": "password", "username": username, "password": password},
        headers={"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"},
    )
    if response.status_code != 200:
        raise ArubaError(f"Aruba sign-in failed ({response.status_code}): {response.text[:300]}")
    body = response.json()
    _token.update(value=body["access_token"], expires_at=time.time() + int(body.get("expires_in", 1800)),
                  environment=env, username=username)
    return _token["value"]


async def check_invoice(xml: bytes) -> dict:
    """Validate the XML with Aruba's dry run. Returns a result dict to store with the draft."""
    _credentials()  # fail before any network call if they are missing
    env = environment()
    _, ws_host = HOSTS[env]
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        token = await _access_token(client, env)
        response = await client.post(
            f"{ws_host}/services/invoice/upload",
            json=dry_run_payload(xml),
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        )
    checked_at = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
    try:
        body = response.json()
    except ValueError:
        body = {}
    code = str(body.get("errorCode", ""))
    return {
        "ok": response.status_code == 200 and code == "0000",
        "http_status": response.status_code,
        "error_code": code,
        "error_description": body.get("errorDescription") or response.text[:500],
        "environment": env,
        "checked_at": checked_at,
    }
