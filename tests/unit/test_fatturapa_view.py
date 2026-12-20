import datetime
from decimal import Decimal

import pytest

import fatturapa
import fatturapa_view
from tests.unit.einvoice_fixtures import complete_settings


def review(settings=None, **overrides):
    data = dict(
        year=2026, number=12, invoice_date=datetime.date(2026, 12, 19),
        period_start=datetime.date(2026, 12, 1), period_end=datetime.date(2026, 12, 31),
        salary=Decimal(6625),
    )
    data.update(overrides)
    built = fatturapa.build(settings or complete_settings(), fatturapa.InvoiceInput(**data))
    return fatturapa_view.parse(built.xml)


@pytest.mark.unit
class TestParse:
    def test_reads_back_what_the_builder_wrote(self):
        r = review()
        assert (r.format, r.transmitter, r.progressivo, r.recipient_code) == ("FPR12", "IT01879020517", "26012", "XXXXXXX")
        assert (r.document_type, r.currency, r.date, r.number, r.total) == ("TD01", "EUR", "2026-12-19", "FPR 12/26", "6625.00")
        assert r.causale.startswith("Operazione non soggetta a ritenuta")
        assert r.stamp_duty == ""

    def test_parties(self):
        r = review()
        assert r.supplier.name == "Mario Rossi"
        assert r.supplier.vat == "IT01234567890"
        assert r.supplier.tax_code == "RSSMRA80A01H703X"
        assert r.supplier.tax_regime == "RF19"
        assert r.supplier.address == "Via Roma 1, 00100 Roma (RM), IT"
        assert r.supplier.email == "mario@example.com"
        assert r.client.name == "Acme Corp"
        assert r.client.vat == "US123456789"
        assert r.client.address == "1 Main Street, 00000 New York, US"

    def test_lines_summary_and_payment(self):
        r = review(reimbursements=[("Travel", Decimal("85.93"))],
                   settings=complete_settings(reimbursement_vat_nature="N1"))
        assert [(line.description[:10], line.total, line.nature) for line in r.lines] == [
            ("IT Consult", "6625.00", "N2.1"), ("Travel", "85.93", "N1")]
        assert [(s.nature, s.taxable, bool(s.reference)) for s in r.summaries] == [
            ("N2.1", "6625.00", True), ("N1", "85.93", False)]
        assert r.total == "6710.93"
        assert (r.payment.terms, r.payment.method, r.payment.amount) == ("TP02", "MP05", "6710.93")
        assert r.payment.iban == "IT60X0542811101000000123456"
        assert r.payment.due_date == "2026-12-19"

    def test_bollo_other_data_and_attachment(self):
        r = review(settings=complete_settings(stamp_duty=True, other_data_type="INVCONT", attach_pdf=True),
                   pdf=b"%PDF-1.4 fake", pdf_filename="invoice.pdf")
        assert r.stamp_duty == "2.00"
        assert r.lines[0].other_data == ["INVCONT"]
        assert [(a.name, a.format, a.size_bytes) for a in r.attachments] == [("invoice.pdf", "PDF", 13)]

    def test_malformed_xml_raises(self):
        with pytest.raises(fatturapa_view.ET.ParseError):
            fatturapa_view.parse(b"<not xml")

    def test_labels_and_fingerprint(self):
        assert fatturapa_view.label("MP05") == "Bonifico"
        assert fatturapa_view.label("ZZ99") == ""
        assert fatturapa_view.xml_fingerprint(b"a") != fatturapa_view.xml_fingerprint(b"b")
