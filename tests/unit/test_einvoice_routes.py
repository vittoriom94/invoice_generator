import datetime
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

import einvoice_service
import storage
from server import app
from tests.unit.einvoice_fixtures import complete_settings


@pytest.fixture(autouse=True)
def config(sample_config, monkeypatch):
    sample_config.default_currency = "EUR"
    monkeypatch.delenv("ARUBA_USERNAME", raising=False)
    monkeypatch.delenv("ARUBA_PASSWORD", raising=False)
    with patch("einvoice_service.get_config", return_value=sample_config):
        yield


@pytest.fixture
def client():
    return TestClient(app, follow_redirects=False)


@pytest.fixture
def draft_id(temp_db):
    storage.save_einvoice_settings(complete_settings())
    return einvoice_service.create_or_update_draft(
        datetime.date(2026, 12, 31), datetime.date(2026, 12, 1), datetime.date(2026, 12, 31), 6625.0, [])


def form_from(settings):
    data = {k: str(v) for k, v in settings.model_dump().items() if not isinstance(v, bool)}
    data.update({k: "on" for k, v in settings.model_dump().items() if v is True})
    return data


@pytest.mark.unit
class TestSettingsPage:
    def test_unsaved_settings_are_prefilled_from_config(self, client, temp_db):
        response = client.get("/settings")
        assert response.status_code == 200
        assert "Not saved yet" in response.text
        assert 'value="Acme Corp"' in response.text

    def test_save_then_read_back(self, client, temp_db):
        response = client.post("/settings", data=form_from(complete_settings(attach_pdf=True)))
        assert response.status_code == 303
        saved = storage.get_einvoice_settings()
        assert saved.supplier_tax_code == "RSSMRA80A01H703X"
        assert saved.attach_pdf is True
        assert saved.stamp_duty is False  # unchecked box

    def test_invalid_values_are_shown_and_not_saved(self, client, temp_db):
        response = client.post("/settings", data={**form_from(complete_settings()), "supplier_zip": "12"})
        assert response.status_code == 400
        assert "Not saved" in response.text
        assert storage.get_einvoice_settings() is None


@pytest.mark.unit
class TestEInvoicesPage:
    def test_lists_drafts_without_the_aruba_button_when_not_configured(self, client, draft_id):
        response = client.get("/einvoices")
        assert response.status_code == 200
        assert "FPR 12/26" in response.text
        assert f"/einvoices/{draft_id}/check" not in response.text

    def test_shows_the_aruba_button_when_configured(self, client, draft_id, monkeypatch):
        monkeypatch.setenv("ARUBA_USERNAME", "u")
        monkeypatch.setenv("ARUBA_PASSWORD", "p")
        assert f"/einvoices/{draft_id}/check" in client.get("/einvoices").text

    def test_download_xml(self, client, draft_id):
        response = client.get(f"/einvoices/{draft_id}/xml")
        assert response.status_code == 200
        assert response.headers["content-disposition"] == 'attachment; filename="IT01234567890_26012.xml"'
        assert b"<Numero>FPR 12/26</Numero>" in response.content

    def test_mark_sent_then_delete_is_refused(self, client, draft_id):
        assert client.post(f"/einvoices/{draft_id}/status", data={"status": "sent"}).status_code == 303
        assert storage.get_draft(draft_id).status == "sent"
        response = client.post(f"/einvoices/{draft_id}/delete")
        assert "cannot+be+deleted" in response.headers["location"]
        assert storage.get_draft(draft_id) is not None

    def test_delete_draft(self, client, draft_id):
        client.post(f"/einvoices/{draft_id}/delete")
        assert storage.get_draft(draft_id) is None

    def test_check_without_credentials_reports_and_calls_nothing(self, client, draft_id):
        with patch("aruba.httpx.AsyncClient") as http:
            response = client.post(f"/einvoices/{draft_id}/check")
        http.assert_not_called()
        assert "Aruba+check+failed" in response.headers["location"]

    def test_check_stores_the_result(self, client, draft_id):
        result = {"ok": True, "http_status": 200, "error_code": "0000", "error_description": "ok",
                  "environment": "demo", "checked_at": "2026-12-19T12:00:00+00:00"}
        with patch("aruba.check_invoice", AsyncMock(return_value=result)):
            client.post(f"/einvoices/{draft_id}/check")
        assert storage.get_draft(draft_id).check_result["ok"] is True
        assert "no errors" in client.get("/einvoices").text

    def test_missing_draft_is_404(self, client, temp_db):
        assert client.get("/einvoices/999/xml").status_code == 404


OK_RESULT = {"ok": True, "http_status": 200, "error_code": "0000", "error_description": "ok",
             "environment": "demo", "checked_at": "2026-12-19T12:00:00+00:00"}


@pytest.mark.unit
class TestReviewPage:
    def test_shows_the_invoice_read_from_the_xml(self, client, draft_id):
        response = client.get(f"/einvoices/{draft_id}")
        assert response.status_code == 200
        for text in ("FPR 12/26", "Acme Corp", "US123456789", "IT60X0542811101000000123456",
                     "Bonifico", "Forfettario", "6625.00", "Aruba check not available"):
            assert text in response.text, text

    def test_without_aruba_a_clean_draft_is_ready(self, client, draft_id):
        assert "Ready to upload to Aruba" in client.get(f"/einvoices/{draft_id}").text

    def test_with_aruba_it_is_ready_only_after_a_passing_check(self, client, draft_id, monkeypatch):
        monkeypatch.setenv("ARUBA_USERNAME", "u")
        monkeypatch.setenv("ARUBA_PASSWORD", "p")
        assert "Not ready yet" in client.get(f"/einvoices/{draft_id}").text
        with patch("aruba.check_invoice", AsyncMock(return_value=dict(OK_RESULT))):
            response = client.post(f"/einvoices/{draft_id}/check", data={"back": "review"})
        assert response.headers["location"].startswith(f"/einvoices/{draft_id}?")
        page = client.get(f"/einvoices/{draft_id}").text
        assert "Ready to upload to Aruba" in page
        assert "Aruba dry run passed on this exact file" in page

    def test_a_check_goes_stale_when_the_xml_changes(self, client, draft_id, monkeypatch):
        monkeypatch.setenv("ARUBA_USERNAME", "u")
        monkeypatch.setenv("ARUBA_PASSWORD", "p")
        with patch("aruba.check_invoice", AsyncMock(return_value=dict(OK_RESULT))):
            client.post(f"/einvoices/{draft_id}/check")
        storage.update_draft(draft_id, xml=storage.get_draft(draft_id).xml.replace(b"Acme", b"Acne"))
        assert "The XML changed after the last Aruba check" in client.get(f"/einvoices/{draft_id}").text
        assert "the XML changed since" in client.get("/einvoices").text

    def test_a_failed_check_is_shown(self, client, draft_id, monkeypatch):
        monkeypatch.setenv("ARUBA_USERNAME", "u")
        monkeypatch.setenv("ARUBA_PASSWORD", "p")
        failed = {**OK_RESULT, "ok": False, "error_code": "0004", "error_description": "Bad P.IVA"}
        with patch("aruba.check_invoice", AsyncMock(return_value=failed)):
            client.post(f"/einvoices/{draft_id}/check", data={"back": "review"})
        page = client.get(f"/einvoices/{draft_id}").text
        assert "Aruba dry run failed: 0004 Bad P.IVA" in page
        assert "Not ready yet" in page

    def test_actions_return_to_the_review_page(self, client, draft_id):
        response = client.post(f"/einvoices/{draft_id}/rebuild", data={"back": "review"})
        assert response.headers["location"].startswith(f"/einvoices/{draft_id}?")
        response = client.post(f"/einvoices/{draft_id}/status", data={"status": "sent", "back": "review"})
        assert response.headers["location"].startswith(f"/einvoices/{draft_id}?")
        assert "Marked as sent" in client.get(f"/einvoices/{draft_id}").text

    def test_back_only_accepts_the_review_page(self, client, draft_id):
        response = client.post(f"/einvoices/{draft_id}/rebuild", data={"back": "https://example.com"})
        assert response.headers["location"].startswith("/einvoices?")

    def test_unreadable_xml_is_reported(self, client, draft_id):
        storage.update_draft(draft_id, xml=b"<broken")
        assert "The XML could not be read" in client.get(f"/einvoices/{draft_id}").text

    def test_pdf(self, client, draft_id):
        assert client.get(f"/einvoices/{draft_id}/pdf").status_code == 404  # this draft has none
        storage.update_draft(draft_id, pdf=b"%PDF-1.4 fake", pdf_filename="inv.pdf")
        response = client.get(f"/einvoices/{draft_id}/pdf")
        assert response.headers["content-type"] == "application/pdf"
        assert response.content == b"%PDF-1.4 fake"

    def test_missing_draft_is_404(self, client, temp_db):
        assert client.get("/einvoices/999").status_code == 404
