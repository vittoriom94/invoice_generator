import datetime
import xml.etree.ElementTree as ET
from decimal import Decimal

import pytest

import fatturapa
from tests.unit.einvoice_fixtures import complete_settings

NS = {"p": fatturapa.NAMESPACE}


def build(settings=None, **overrides):
    data = dict(
        year=2026, number=12, invoice_date=datetime.date(2026, 12, 19),
        period_start=datetime.date(2026, 12, 1), period_end=datetime.date(2026, 12, 31),
        salary=Decimal(6625),
    )
    data.update(overrides)
    return fatturapa.build(settings or complete_settings(), fatturapa.InvoiceInput(**data))


def parse(result):
    return ET.fromstring(result.xml)


def text(root, path):
    return root.find(path).text


@pytest.mark.unit
class TestBuild:
    def test_complete_settings_have_no_issues(self):
        assert build().issues == []

    def test_root_is_fpr12_in_the_fatturapa_namespace(self):
        result = build()
        root = parse(result)
        assert root.tag == f"{{{fatturapa.NAMESPACE}}}FatturaElettronica"
        assert root.get("versione") == "FPR12"
        assert result.xml.startswith(b"<?xml version='1.0' encoding='UTF-8'?>")

    def test_transmission_uses_aruba_as_transmitter(self):
        root = parse(build())
        t = "FatturaElettronicaHeader/DatiTrasmissione/"
        assert text(root, t + "IdTrasmittente/IdPaese") == "IT"
        assert text(root, t + "IdTrasmittente/IdCodice") == "01879020517"
        assert text(root, t + "FormatoTrasmissione") == "FPR12"
        assert text(root, t + "CodiceDestinatario") == "XXXXXXX"
        assert text(root, t + "ProgressivoInvio") == "26012"

    def test_supplier_and_client(self):
        root = parse(build())
        c = "FatturaElettronicaHeader/CedentePrestatore/"
        assert text(root, c + "DatiAnagrafici/IdFiscaleIVA/IdCodice") == "01234567890"
        assert text(root, c + "DatiAnagrafici/CodiceFiscale") == "RSSMRA80A01H703X"
        assert text(root, c + "DatiAnagrafici/RegimeFiscale") == "RF19"
        assert text(root, c + "Sede/Provincia") == "RM"
        cl = "FatturaElettronicaHeader/CessionarioCommittente/"
        assert text(root, cl + "DatiAnagrafici/IdFiscaleIVA/IdPaese") == "US"
        assert text(root, cl + "DatiAnagrafici/Anagrafica/Denominazione") == "Acme Corp"
        assert text(root, cl + "Sede/CAP") == "00000"
        assert root.find(cl + "Sede/Provincia") is None  # omitted for a foreign client

    def test_document_number_total_and_causale(self):
        result = build()
        root = parse(result)
        d = "FatturaElettronicaBody/DatiGenerali/DatiGeneraliDocumento/"
        assert result.display_number == "FPR 12/26"
        assert text(root, d + "Numero") == "FPR 12/26"
        assert text(root, d + "TipoDocumento") == "TD01"
        assert text(root, d + "Data") == "2026-12-19"
        assert text(root, d + "ImportoTotaleDocumento") == "6625.00"
        assert text(root, d + "Causale").startswith("Operazione non soggetta a ritenuta")
        assert root.find(d + "DatiBollo") is None
        assert result.filename == "IT01234567890_26012.xml"

    def test_document_children_follow_schema_order(self):
        root = parse(build(complete_settings(stamp_duty=True)))
        tags = [e.tag for e in root.find("FatturaElettronicaBody/DatiGenerali/DatiGeneraliDocumento")]
        assert tags == ["TipoDocumento", "Divisa", "Data", "Numero", "DatiBollo", "ImportoTotaleDocumento", "Causale"]

    def test_line_matches_the_aruba_invoice_layout(self):
        root = parse(build())
        line = root.find("FatturaElettronicaBody/DatiBeniServizi/DettaglioLinee")
        assert [e.tag for e in line] == [
            "NumeroLinea", "Descrizione", "Quantita", "PrezzoUnitario", "PrezzoTotale", "AliquotaIVA", "Natura"]
        assert text(line, "Descrizione") == "IT Consulting 01/12/2026 31/12/2026"
        assert text(line, "PrezzoTotale") == "6625.00"
        assert text(line, "Natura") == "N2.1"

    def test_reimbursements_become_lines_and_are_summarised_by_nature(self):
        settings = complete_settings(reimbursement_vat_nature="N1")
        result = build(settings, reimbursements=[("Train", Decimal("42.5")), ("Hotel", Decimal("43.43"))])
        root = parse(result)
        lines = root.findall("FatturaElettronicaBody/DatiBeniServizi/DettaglioLinee")
        assert [text(l, "NumeroLinea") for l in lines] == ["1", "2", "3"]
        assert text(lines[1], "PrezzoTotale") == "42.50"
        summaries = root.findall("FatturaElettronicaBody/DatiBeniServizi/DatiRiepilogo")
        assert [(text(s, "Natura"), text(s, "ImponibileImporto")) for s in summaries] == [
            ("N2.1", "6625.00"), ("N1", "85.93")]
        assert summaries[0].find("RiferimentoNormativo") is not None
        assert summaries[1].find("RiferimentoNormativo") is None
        assert result.total == Decimal("6710.93")

    def test_payment(self):
        root = parse(build(complete_settings(payment_due_days=30)))
        p = root.find("FatturaElettronicaBody/DatiPagamento")
        assert text(p, "CondizioniPagamento") == "TP02"
        detail = p.find("DettaglioPagamento")
        assert [e.tag for e in detail] == [
            "ModalitaPagamento", "DataScadenzaPagamento", "ImportoPagamento", "IstitutoFinanziario", "IBAN"]
        assert text(detail, "ModalitaPagamento") == "MP05"
        assert text(detail, "DataScadenzaPagamento") == "2027-01-18"
        assert text(detail, "IBAN") == "IT60X0542811101000000123456"

    def test_optional_bollo_other_data_and_attachment(self):
        settings = complete_settings(stamp_duty=True, other_data_type="INVCONT", attach_pdf=True)
        root = parse(build(settings, pdf=b"%PDF-1.4 test", pdf_filename="Invoice.pdf"))
        assert text(root, ".//DatiBollo/ImportoBollo") == "2.00"
        assert text(root, ".//DettaglioLinee/AltriDatiGestionali/TipoDato") == "INVCONT"
        assert text(root, ".//Allegati/NomeAttachment") == "Invoice.pdf"
        assert text(root, ".//Allegati/Attachment") == "JVBERi0xLjQgdGVzdA=="

    def test_pdf_not_attached_unless_enabled(self):
        root = parse(build(pdf=b"%PDF", pdf_filename="Invoice.pdf"))
        assert root.find(".//Allegati") is None

    def test_long_causale_is_split_into_200_character_elements(self):
        settings = complete_settings()
        settings.causale = "x" * 250  # bypass the form's own limit
        root = parse(build(settings))
        assert [len(e.text) for e in root.findall(".//Causale")] == [200, 50]

    def test_missing_settings_are_reported(self):
        issues = build(complete_settings(supplier_tax_code="", iban="")).issues
        assert "Missing: Your codice fiscale" in issues
        assert "Missing: IBAN (needed for bank transfer)" in issues

    def test_italian_vat_number_must_have_11_digits(self):
        assert "Missing: Your P.IVA must be 11 digits" in build(complete_settings(supplier_vat_number="123456789")).issues

    def test_text_sdi_rejects_is_reported(self):
        issues = build(complete_settings(client_name="Acme ✓ Corp", supplier_address="x" * 61)).issues
        assert any(i.startswith("Denominazione has characters SdI does not accept") for i in issues)
        assert any(i.startswith("Indirizzo is 61 characters") for i in issues)

    def test_bad_description_template_is_reported_not_raised(self):
        result = build(complete_settings(line_description="Consulting {when}"))
        assert any("Line description template is invalid" in i for i in result.issues)


@pytest.mark.unit
class TestSettingsValidation:
    def test_codes_are_normalised(self):
        s = complete_settings(iban="it60 x054 2811 1010 0000 0123 456", supplier_province="rm")
        assert s.iban == "IT60X0542811101000000123456"
        assert s.supplier_province == "RM"

    @pytest.mark.parametrize("field,value", [
        ("supplier_zip", "123"), ("recipient_code", "ABC"), ("tax_regime", "19"),
        ("vat_nature", "2.1"), ("number_format", "FPR/{yy}"), ("iban", "not an iban"),
    ])
    def test_invalid_values_are_rejected(self, field, value):
        with pytest.raises(ValueError):
            complete_settings(**{field: value})
