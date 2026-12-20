import pytest
from fastapi.testclient import TestClient

import config
import db
import storage
import vault
from server import app
from tests.unit.einvoice_fixtures import complete_settings


@pytest.fixture
def client(temp_db):
    return TestClient(app, follow_redirects=False)


def you_form(**overrides):
    form = {"employee.name": "Mario", "employee.surname": "Rossi", "employee.email": "mario@example.com",
            "employee.phone": "", "employee.vat_number": "01234567890", "employee.address.street": "Via Roma 1",
            "employee.address.zip_code": "00100", "employee.address.city": "Roma",
            "employee.address.state": "RM", "employee.address.country": "IT"}
    form.update(overrides)
    return form


@pytest.mark.unit
class TestSettingsPage:
    def test_page_has_a_sidebar_with_every_section(self, client):
        page = client.get("/settings").text
        for anchor in ("you", "employer", "bank", "invoice", "plugins", "passwords",
                       "einvoice-supplier", "einvoice-client", "einvoice-document", "einvoice-payment"):
            assert f'href="#{anchor}"' in page, anchor
            assert f'id="{anchor}"' in page, anchor
        assert "No settings saved yet" in page

    def test_save_a_section(self, client):
        response = client.post("/settings/you", data=you_form())
        assert response.status_code == 303
        assert response.headers["location"].endswith("#you")
        cfg = config.get_config()
        assert (cfg.employee.name, cfg.employee.address.zip_code) == ("Mario", "00100")
        assert 'value="Mario"' in client.get("/settings").text

    def test_sections_save_independently(self, client):
        client.post("/settings/you", data=you_form())
        client.post("/settings/invoice", data={"default_currency": "EUR", "default_invoice_amount": "6625"})
        cfg = config.get_config()
        assert cfg.employee.name == "Mario" and cfg.default_invoice_amount == 6625

    def test_invalid_value_is_shown_and_nothing_saved(self, client):
        response = client.post("/settings/invoice", data={"default_currency": "EUR", "default_invoice_amount": "lots"})
        assert response.status_code == 400
        assert "Not saved" in response.text and 'value="lots"' in response.text
        assert storage.get_setting("config") is None

    def test_unknown_section(self, client):
        assert client.post("/settings/nope", data={}).status_code == 404

    def test_plugins(self, client):
        response = client.post("/settings/plugins", data={
            "plugins.email.enabled": "on", "plugins.email.order": "5",
            "plugins.email.config.recipient": "boss@example.com", "plugins.email.config.send": "on",
            "plugins.einvoice.order": "3", "plugins.reimbursement_form.order": "1",
            "plugins.reimbursement_form.config.pdf_path": "form.pdf",
        })
        assert response.status_code == 303
        plugins = {p.name: p for p in config.get_config().plugins}
        assert plugins["email"].enabled and plugins["email"].order == 5
        assert plugins["email"].config.send is True and plugins["email"].config.recipient == "boss@example.com"
        assert not plugins["einvoice"].enabled

    def test_plugin_error_is_shown(self, client):
        response = client.post("/settings/plugins", data={"plugins.email.order": "first"})
        assert response.status_code == 400
        assert 'value="first"' in response.text
        assert storage.get_setting("config") is None


@pytest.mark.unit
class TestPasswords:
    def test_saved_encrypted_and_never_shown(self, client):
        response = client.post("/settings/passwords", data={
            "aruba.username": "aruba-user", "aruba.environment": "demo",
            "secret.aruba_password": "s3cret-aruba", "secret.email_password": "s3cret-mail"})
        assert response.status_code == 303
        assert vault.get_secret("aruba_password") == "s3cret-aruba"
        assert config.aruba_settings() == {"username": "aruba-user", "environment": "demo"}
        with db.session() as s:
            assert all("s3cret" not in row.ciphertext for row in s.query(db.Secret))
        page = client.get("/settings").text
        assert "s3cret" not in page
        assert page.count(">set<") == 2

    def test_empty_field_keeps_the_password(self, client):
        vault.set_secret("email_password", "keep-me")
        client.post("/settings/passwords", data={"aruba.username": "", "aruba.environment": "production",
                                                 "secret.email_password": ""})
        assert vault.get_secret("email_password") == "keep-me"

    def test_remove(self, client):
        vault.set_secret("email_password", "old")
        client.post("/settings/passwords", data={"aruba.environment": "production", "secret.email_password.clear": "on"})
        assert not vault.is_set("email_password")

    def test_without_a_key_the_page_explains_and_saving_fails(self, client, monkeypatch):
        monkeypatch.delenv("CONFIG_ENCRYPTION_KEY")
        assert "CONFIG_ENCRYPTION_KEY is not set" in client.get("/settings").text
        response = client.post("/settings/passwords", data={"aruba.environment": "production",
                                                            "secret.email_password": "pw"})
        assert response.status_code == 400
        assert not vault.is_set("email_password")

    def test_a_password_from_another_key_is_flagged(self, client, monkeypatch):
        from cryptography.fernet import Fernet

        vault.set_secret("email_password", "pw")
        monkeypatch.setenv("CONFIG_ENCRYPTION_KEY", Fernet.generate_key().decode())
        assert vault.status("email_password") == "unreadable"
        assert "Stored with a different CONFIG_ENCRYPTION_KEY" in client.get("/settings").text

    def test_unknown_environment(self, client):
        response = client.post("/settings/passwords", data={"aruba.environment": "staging"})
        assert response.status_code == 400


@pytest.mark.unit
class TestEInvoiceSettings:
    def test_save(self, client):
        data = {k: str(v) for k, v in complete_settings().model_dump().items() if not isinstance(v, bool)}
        response = client.post("/settings/einvoice", data=data)
        assert response.status_code == 303
        assert storage.get_einvoice_settings().supplier_tax_code == "RSSMRA80A01H703X"


@pytest.mark.unit
class TestGenerateWithoutConfig:
    def test_generate_invoice_says_to_fill_in_settings(self, client):
        response = client.post("/generate_invoice", data={"data": "{}"})
        assert response.status_code == 409
        assert "Settings" in response.json()["detail"]
