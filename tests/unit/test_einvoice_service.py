import datetime
import xml.etree.ElementTree as ET
from unittest.mock import patch

import pytest

import einvoice_service
import storage
from tests.unit.einvoice_fixtures import complete_settings

D = datetime.date


@pytest.fixture(autouse=True)
def eur_config(sample_config):
    sample_config.default_currency = "EUR"
    with patch("einvoice_service.get_config", return_value=sample_config):
        yield sample_config


def draft_for(month: int, year: int = 2026, salary: float = 6625.0, reimbursements=()):
    last = (D(year + (month == 12), month % 12 + 1, 1) - datetime.timedelta(days=1)).day
    return einvoice_service.create_or_update_draft(
        D(year, month, last), D(year, month, 1), D(year, month, last), salary, list(reimbursements),
        b"%PDF", "Invoice.pdf",
    )


@pytest.mark.unit
class TestDrafts:
    def test_draft_takes_the_next_number_and_advances_the_counter(self, temp_db):
        storage.save_einvoice_settings(complete_settings(next_number=12, next_number_year=2026))
        draft = storage.get_draft(draft_for(12))
        assert (draft.year, draft.number, draft.display_number) == (2026, 12, "FPR 12/26")
        assert draft.issues == []
        assert storage.get_einvoice_settings().next_number == 13

    def test_regenerating_the_same_period_keeps_the_number_and_overwrites(self, temp_db):
        storage.save_einvoice_settings(complete_settings())
        first = draft_for(12, salary=6000)
        second = draft_for(12, salary=6625)
        assert first == second
        assert len(storage.list_drafts()) == 1
        assert str(storage.get_draft(first).total) == "6625.00"
        assert storage.get_einvoice_settings().next_number == 13

    def test_a_sent_draft_is_never_overwritten(self, temp_db):
        storage.save_einvoice_settings(complete_settings())
        first = draft_for(12)
        storage.update_draft(first, status="sent")
        second = draft_for(12)
        assert second != first
        assert storage.get_draft(second).number == 13
        assert storage.get_draft(first).status == "sent"

    def test_new_year_restarts_from_one(self, temp_db):
        storage.save_einvoice_settings(complete_settings(next_number=13, next_number_year=2026))
        draft = storage.get_draft(draft_for(1, year=2027))
        assert draft.display_number == "FPR 1/27"
        settings = storage.get_einvoice_settings()
        assert (settings.next_number, settings.next_number_year) == (2, 2027)

    def test_numbers_already_used_are_skipped(self, temp_db):
        storage.save_einvoice_settings(complete_settings(next_number=5))
        draft_for(11)  # takes 5
        storage.save_einvoice_settings(complete_settings(next_number=5))  # someone set it back
        assert storage.get_draft(draft_for(12)).number == 6

    def test_without_saved_settings_the_draft_says_so_and_the_counter_stays(self, temp_db):
        draft = storage.get_draft(draft_for(12))
        assert draft.issues[0].startswith("E-invoice settings were never saved")
        assert storage.get_einvoice_settings() is None

    def test_reimbursements_are_stored_and_rebuilt(self, temp_db):
        storage.save_einvoice_settings(complete_settings())
        draft_id = draft_for(12, reimbursements=[("Train", 42.5)])
        storage.save_einvoice_settings(complete_settings(number_format="INV-{yyyy}-{number}"))
        assert einvoice_service.rebuild_draft(draft_id)
        draft = storage.get_draft(draft_id)
        assert draft.display_number == "INV-2026-12"
        root = ET.fromstring(draft.xml)
        assert root.find(".//Numero").text == "INV-2026-12"
        assert len(root.findall(".//DettaglioLinee")) == 2
        assert str(draft.total) == "6667.50"

    def test_sent_drafts_are_not_rebuilt_or_deleted(self, temp_db):
        storage.save_einvoice_settings(complete_settings())
        draft_id = draft_for(12)
        storage.update_draft(draft_id, status="sent")
        assert not einvoice_service.rebuild_draft(draft_id)
        assert not storage.delete_draft(draft_id)
        assert storage.get_draft(draft_id) is not None

    def test_non_eur_currency_is_flagged(self, temp_db, eur_config):
        eur_config.default_currency = "USD"
        storage.save_einvoice_settings(complete_settings())
        assert any("must be in EUR" in i for i in storage.get_draft(draft_for(12)).issues)


@pytest.mark.unit
class TestSettingsFromConfig:
    def test_prefills_from_config(self, temp_db):
        settings = einvoice_service.settings_from_config()
        assert settings.supplier_first_name == "John"
        assert settings.client_name == "Acme Corp"
        assert settings.client_country == "US"  # "USA" in config
        assert settings.supplier_province == "NY"
        assert settings.supplier_zip == "10001"
        assert settings.bank_name == "Test Bank"


@pytest.mark.unit
class TestPlugin:
    async def test_plugin_saves_a_draft(self, temp_db, sample_invoice_data):
        from src.plugins import einvoice as plugin

        storage.save_einvoice_settings(complete_settings())
        with patch("invoice_generator.get_config") as cfg:
            cfg.return_value.default_invoice_amount = 6625.0
            await plugin.run(None, sample_invoice_data, b"%PDF", "Invoice.pdf", [])
        [draft] = storage.list_drafts()
        assert (draft.period_start, draft.period_end) == (D(2024, 1, 1), D(2024, 1, 31))
        assert str(draft.total) == "6675.00"  # 6625 + the 50.00 reimbursement
        assert "<Descrizione>Office Supplies</Descrizione>" in draft.xml.decode()

    async def test_plugin_never_raises(self, temp_db, sample_invoice_data):
        from src.plugins import einvoice as plugin

        with patch("einvoice_service.create_or_update_draft", side_effect=RuntimeError("db down")), \
             patch("invoice_generator.get_config"):
            await plugin.run(None, sample_invoice_data, b"%PDF", "Invoice.pdf", [])
