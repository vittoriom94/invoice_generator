import base64

import pytest
from pydantic import ValidationError

import config
import storage
import vault


def full_config(**overrides) -> dict:
    data = config.blank_config()
    data["employee"].update(name="Mario", surname="Rossi", email="mario@example.com")
    data["employer"]["company"] = "Acme Corp"
    data.update(overrides)
    return data


@pytest.mark.unit
class TestConfigStore:
    def test_no_config_yet(self, temp_db):
        with pytest.raises(config.ConfigMissing):
            config.get_config()
        data, saved = config.config_data()
        assert saved is False and data == config.blank_config()

    def test_blank_config_is_valid(self, temp_db):
        config.save_config_data(config.blank_config())
        assert [p.name for p in config.get_config().plugins] == ["reimbursement_form", "email", "einvoice"]

    def test_save_then_read_and_cache_is_refreshed(self, temp_db):
        config.save_config_data(full_config())
        first = config.get_config()
        assert first is config.get_config()  # cached
        config.save_config_data(full_config(default_invoice_amount=7000))
        assert config.get_config().default_invoice_amount == 7000

    def test_invalid_config_is_not_saved(self, temp_db):
        with pytest.raises(ValidationError):
            config.save_config_data(full_config(default_invoice_amount="lots"))
        assert storage.get_setting("config") is None

    def test_numbers_in_text_fields_are_kept_as_text(self, temp_db):
        data = full_config()
        data["employee"]["address"]["zip_code"] = 84100
        config.save_config_data(data)
        assert config.get_config().employee.address.zip_code == "84100"
        assert storage.get_setting("config")["employee"]["address"]["zip_code"] == "84100"

    def test_stored_document_has_no_plugin_functions(self, temp_db):
        config.save_config_data(full_config())
        assert all("run" not in p for p in storage.get_setting("config")["plugins"])


YAML = """
default_currency: "EUR"
default_invoice_amount: 6625
employee:
  name: "Mario"
  surname: "Rossi"
  vat_number: "01234567890"
  email: "mario@example.com"
  phone: "+39 000"
  address: {street: "Via Roma 1", city: "Roma", state: "RM", country: "Italy", zip_code: 84100}
  bank: {name: "Banca Esempio", account: "IT60X0542811101000000123456", routing: "BIC"}
employer:
  name: "Jane"
  company: "Acme Corp"
  address: {street: "1 Main St", city: "New York", state: "NY", country: "USA", zip_code: "10001"}
plugins:
  - name: "email"
    order: 2
    enabled: true
    config: {send: false, recipient: "boss@example.com", email_password_secret: "EMAIL_PASSWORD"}
"""


@pytest.mark.unit
class TestImportConfigFile:
    @pytest.fixture
    def yml(self, tmp_path):
        path = tmp_path / "config.yml"
        path.write_text(YAML, encoding="utf-8")
        return str(path)

    def test_imports_the_file_and_the_passwords(self, temp_db, yml, monkeypatch):
        monkeypatch.setenv("EMAIL_PASSWORD", base64.b64encode(b"gmail-app-pw").decode())
        monkeypatch.setenv("ARUBA_USERNAME", "aruba-user")
        monkeypatch.setenv("ARUBA_PASSWORD", "aruba-pw")
        notes = config.import_config_file(yml)

        assert notes[0].startswith("Imported")
        cfg = config.get_config()
        assert cfg.employee.name == "Mario"
        assert cfg.employee.address.zip_code == "84100"  # unquoted in YAML, read as a number
        [email] = cfg.plugins
        assert email.enabled and email.config.recipient == "boss@example.com"
        assert "email_password_secret" not in storage.get_setting("config")["plugins"][0]["config"]
        assert vault.get_secret("email_password") == "gmail-app-pw"
        assert vault.get_secret("aruba_password") == "aruba-pw"
        assert config.aruba_settings() == {"username": "aruba-user", "environment": "production"}

    def test_passwords_are_stored_encrypted(self, temp_db, yml, monkeypatch):
        import db

        monkeypatch.setenv("EMAIL_PASSWORD", base64.b64encode(b"gmail-app-pw").decode())
        config.import_config_file(yml)
        with db.session() as s:
            ciphertext = s.get(db.Secret, "email_password").ciphertext
        assert "gmail-app-pw" not in ciphertext

    def test_runs_only_once(self, temp_db, yml):
        config.import_config_file(yml)
        config.save_config_data(full_config(default_invoice_amount=1))
        assert config.import_config_file(yml) == []
        assert config.get_config().default_invoice_amount == 1

    def test_without_a_key_the_config_is_imported_but_not_the_passwords(self, temp_db, yml, monkeypatch):
        monkeypatch.setenv("EMAIL_PASSWORD", base64.b64encode(b"pw").decode())
        monkeypatch.delenv("CONFIG_ENCRYPTION_KEY")
        notes = config.import_config_file(yml)
        assert config.get_config().employee.name == "Mario"
        assert any("not imported" in n and "CONFIG_ENCRYPTION_KEY" in n for n in notes)
        monkeypatch.setenv("CONFIG_ENCRYPTION_KEY", __import__("cryptography.fernet").fernet.Fernet.generate_key().decode())
        assert not vault.is_set("email_password")

    def test_invalid_file_is_not_imported(self, temp_db, tmp_path):
        path = tmp_path / "bad.yml"
        path.write_text("default_currency: EUR\n", encoding="utf-8")
        [note] = config.import_config_file(str(path))
        assert "not imported" in note
        assert storage.get_setting("config") is None

    def test_missing_file(self, temp_db, tmp_path):
        [note] = config.import_config_file(str(tmp_path / "nope.yml"))
        assert "Settings page" in note


@pytest.mark.unit
class TestVault:
    def test_round_trip_and_clear(self, temp_db):
        assert vault.get_secret("email_password") is None
        vault.set_secret("email_password", "pw")
        assert vault.is_set("email_password") and vault.get_secret("email_password") == "pw"
        vault.clear("email_password")
        assert not vault.is_set("email_password")

    def test_without_a_key(self, temp_db, monkeypatch):
        monkeypatch.delenv("CONFIG_ENCRYPTION_KEY")
        assert "not set" in vault.problem()
        with pytest.raises(vault.VaultError):
            vault.set_secret("email_password", "pw")

    def test_invalid_key(self, temp_db, monkeypatch):
        monkeypatch.setenv("CONFIG_ENCRYPTION_KEY", "short")
        assert "not a valid key" in vault.problem()

    def test_unknown_secret_name(self, temp_db):
        with pytest.raises(ValueError):
            vault.set_secret("bank_pin", "1234")
