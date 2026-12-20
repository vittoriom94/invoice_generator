import base64
import json
from unittest.mock import patch

import httpx
import pytest

import aruba


@pytest.fixture(autouse=True)
def credentials(monkeypatch):
    monkeypatch.setenv("ARUBA_USERNAME", "user")
    monkeypatch.setenv("ARUBA_PASSWORD", "secret")
    monkeypatch.setenv("ARUBA_ENVIRONMENT", "demo")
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

    async def test_not_configured(self, monkeypatch):
        monkeypatch.delenv("ARUBA_PASSWORD")
        with pytest.raises(aruba.ArubaError):
            await aruba.check_invoice(b"<xml/>")

    def test_unknown_environment(self, monkeypatch):
        monkeypatch.setenv("ARUBA_ENVIRONMENT", "staging")
        with pytest.raises(aruba.ArubaError):
            aruba.environment()
