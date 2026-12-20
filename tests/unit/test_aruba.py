import base64
import json
from unittest.mock import patch

import httpx
import pytest

import aruba
import config
import storage
import vault


@pytest.fixture(autouse=True)
def credentials(temp_db):
    config.save_aruba_settings("user", "demo")
    vault.set_secret("aruba_password", "secret")
    aruba._token.clear()
    yield
    aruba._token.clear()


def fake_aruba(upload_body: dict):
    """A mock transport standing in for Aruba; records every request it gets."""
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/auth/signin":
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 1800})
        if request.url.path == "/services/invoice/upload":
            return httpx.Response(200, json=upload_body)
        return httpx.Response(404)

    real = httpx.AsyncClient
    factory = lambda **kw: real(transport=httpx.MockTransport(handler), **kw)
    return requests, patch("aruba.httpx.AsyncClient", side_effect=factory)


@pytest.mark.unit
class TestArubaDryRun:
    def test_payload_always_asks_for_a_dry_run(self):
        payload = aruba.dry_run_payload(b"<x/>")
        assert payload == {"dataFile": base64.b64encode(b"<x/>").decode(), "dryRun": True}

    async def test_check_signs_in_then_uploads_with_dry_run_only(self):
        requests, patched = fake_aruba({"errorCode": "0000", "errorDescription": "Operazione effettuata"})
        with patched:
            result = await aruba.check_invoice(b"<xml/>")
        assert [r.url.host for r in requests] == ["demoauth.fatturazioneelettronica.aruba.it",
                                                  "demows.fatturazioneelettronica.aruba.it"]
        signin, upload = requests
        assert b"grant_type=password" in signin.content
        assert upload.headers["authorization"] == "Bearer tok"
        assert json.loads(upload.content)["dryRun"] is True
        assert result["ok"] is True and result["environment"] == "demo"

    async def test_token_is_reused_within_its_lifetime(self):
        requests, patched = fake_aruba({"errorCode": "0000"})
        with patched:
            await aruba.check_invoice(b"<a/>")
            await aruba.check_invoice(b"<b/>")
        assert [r.url.path for r in requests].count("/auth/signin") == 1

    async def test_aruba_error_is_returned_not_raised(self):
        requests, patched = fake_aruba({"errorCode": "0094", "errorDescription": "IdTrasmittente errato"})
        with patched:
            result = await aruba.check_invoice(b"<xml/>")
        assert result["ok"] is False
        assert (result["error_code"], result["error_description"]) == ("0094", "IdTrasmittente errato")

    async def test_not_configured_makes_no_request(self):
        vault.clear("aruba_password")
        assert not aruba.configured()
        requests, patched = fake_aruba({"errorCode": "0000"})
        with patched, pytest.raises(aruba.ArubaError, match="Settings"):
            await aruba.check_invoice(b"<xml/>")
        assert requests == []

    async def test_a_password_from_another_key_is_reported(self, monkeypatch):
        from cryptography.fernet import Fernet

        monkeypatch.setenv("CONFIG_ENCRYPTION_KEY", Fernet.generate_key().decode())
        with pytest.raises(aruba.ArubaError, match="different CONFIG_ENCRYPTION_KEY"):
            await aruba.check_invoice(b"<xml/>")

    def test_signin_sends_the_stored_credentials(self):
        assert aruba._credentials() == ("user", "secret")

    def test_unknown_environment(self):
        storage.save_setting("aruba", {"username": "user", "environment": "staging"})
        with pytest.raises(aruba.ArubaError):
            aruba.environment()
