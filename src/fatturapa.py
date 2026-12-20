"""Build a FatturaPA (FPR12) XML invoice for a private client, the format SdI accepts.

Pure: no database, network or config access, so it can be tested and reused for rebuilds.
Field order follows the official schema (Schema_del_file_xml_FatturaPA_v1.2.x), which is strict
about it.
"""

import base64
import datetime
import xml.etree.ElementTree as ET
from collections import OrderedDict
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from models.einvoice import EInvoiceSettings

NAMESPACE = "http://ivaservizi.agenziaentrate.gov.it/docs/xsd/fatture/v1.2"
ET.register_namespace("p", NAMESPACE)

# Max lengths from the schema, checked rather than silently truncated.
MAX_LENGTHS = {"Indirizzo": 60, "Comune": 60, "Denominazione": 80, "Nome": 60, "Cognome": 60,
               "Descrizione": 1000, "IstitutoFinanziario": 80, "NomeAttachment": 60}


@dataclass
class Line:
    description: str
    amount: Decimal
    nature: str


@dataclass
class InvoiceInput:
    year: int
    number: int
    invoice_date: datetime.date
    period_start: datetime.date
    period_end: datetime.date
    salary: Decimal
    reimbursements: list[tuple[str, Decimal]] = field(default_factory=list)
    pdf: bytes | None = None
    pdf_filename: str | None = None


@dataclass
class BuildResult:
    display_number: str
    filename: str
    xml: bytes
    total: Decimal
    issues: list[str]


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def display_number(settings: EInvoiceSettings, year: int, number: int) -> str:
    return settings.number_format.format(number=number, yy=f"{year % 100:02d}", yyyy=year)


def build(settings: EInvoiceSettings, data: InvoiceInput) -> BuildResult:
    issues = [f"Missing: {m}" for m in settings.missing_fields()]

    number = display_number(settings, data.year, data.number)
    if len(number) > 20:
        issues.append(f"Invoice number '{number}' is longer than 20 characters")
    progressivo = f"{data.year % 100:02d}{data.number:03d}"[-5:]
    filename = f"{settings.supplier_vat_country}{settings.supplier_vat_number}_{progressivo}.xml"

    try:
        main_description = settings.line_description.format(
            start=data.period_start.strftime("%d/%m/%Y"),
            end=data.period_end.strftime("%d/%m/%Y"),
            month=data.period_start.strftime("%m/%Y"),
        )
    except (KeyError, IndexError, ValueError) as exc:
        issues.append(f"Line description template is invalid ({exc}); use {{start}}, {{end}}, {{month}}")
        main_description = settings.line_description

    lines = [Line(main_description, money(data.salary), settings.vat_nature)]
    lines += [Line(name, money(amount), settings.reimbursement_vat_nature) for name, amount in data.reimbursements]
    total = sum((line.amount for line in lines), Decimal("0.00"))

    root = ET.Element(f"{{{NAMESPACE}}}FatturaElettronica", {"versione": "FPR12"})
    _header(ET.SubElement(root, "FatturaElettronicaHeader"), settings, progressivo)
    _body(ET.SubElement(root, "FatturaElettronicaBody"), settings, data, number, lines, total)

    issues += _check_text(root)
    ET.indent(root)
    xml = ET.tostring(root, encoding="UTF-8", xml_declaration=True)
    return BuildResult(number, filename, xml, total, issues)


def _sub(parent: ET.Element, tag: str, text: str | None = None) -> ET.Element:
    element = ET.SubElement(parent, tag)
    if text is not None:
        element.text = text
    return element


def _optional(parent: ET.Element, tag: str, text: str):
    if text:
        _sub(parent, tag, text)


def _sede(parent: ET.Element, address: str, zip_code: str, city: str, province: str, country: str):
    sede = _sub(parent, "Sede")
    _sub(sede, "Indirizzo", address)
    _sub(sede, "CAP", zip_code)
    _sub(sede, "Comune", city)
    _optional(sede, "Provincia", province)
    _sub(sede, "Nazione", country)


def _header(header: ET.Element, s: EInvoiceSettings, progressivo: str):
    trasmissione = _sub(header, "DatiTrasmissione")
    id_trasmittente = _sub(trasmissione, "IdTrasmittente")
    _sub(id_trasmittente, "IdPaese", "IT")
    _sub(id_trasmittente, "IdCodice", s.transmitter_id)
    _sub(trasmissione, "ProgressivoInvio", progressivo)
    _sub(trasmissione, "FormatoTrasmissione", "FPR12")
    _sub(trasmissione, "CodiceDestinatario", s.recipient_code)

    cedente = _sub(header, "CedentePrestatore")
    anagrafici = _sub(cedente, "DatiAnagrafici")
    id_iva = _sub(anagrafici, "IdFiscaleIVA")
    _sub(id_iva, "IdPaese", s.supplier_vat_country)
    _sub(id_iva, "IdCodice", s.supplier_vat_number)
    _optional(anagrafici, "CodiceFiscale", s.supplier_tax_code)
    anagrafica = _sub(anagrafici, "Anagrafica")
    _sub(anagrafica, "Nome", s.supplier_first_name)
    _sub(anagrafica, "Cognome", s.supplier_last_name)
    _sub(anagrafici, "RegimeFiscale", s.tax_regime)
    _sede(cedente, s.supplier_address, s.supplier_zip, s.supplier_city, s.supplier_province, s.supplier_country)
    if s.supplier_email:
        _sub(_sub(cedente, "Contatti"), "Email", s.supplier_email)

    cessionario = _sub(header, "CessionarioCommittente")
    anagrafici = _sub(cessionario, "DatiAnagrafici")
    id_iva = _sub(anagrafici, "IdFiscaleIVA")
    _sub(id_iva, "IdPaese", s.client_vat_country)
    _sub(id_iva, "IdCodice", s.client_vat_code)
    _sub(_sub(anagrafici, "Anagrafica"), "Denominazione", s.client_name)
    _sede(cessionario, s.client_address, s.client_zip, s.client_city, s.client_province, s.client_country)


def _body(body: ET.Element, s: EInvoiceSettings, data: InvoiceInput, number: str, lines: list[Line], total: Decimal):
    documento = _sub(_sub(body, "DatiGenerali"), "DatiGeneraliDocumento")
    _sub(documento, "TipoDocumento", s.document_type)
    _sub(documento, "Divisa", "EUR")
    _sub(documento, "Data", data.invoice_date.isoformat())
    _sub(documento, "Numero", number)
    if s.stamp_duty:
        bollo = _sub(documento, "DatiBollo")
        _sub(bollo, "BolloVirtuale", "SI")
        _sub(bollo, "ImportoBollo", str(money(s.stamp_duty_amount)))
    _sub(documento, "ImportoTotaleDocumento", str(total))
    causale = s.causale.strip()
    while causale:  # Causale is max 200 chars per element and may repeat
        _sub(documento, "Causale", causale[:200])
        causale = causale[200:]

    beni_servizi = _sub(body, "DatiBeniServizi")
    for index, line in enumerate(lines, start=1):
        detail = _sub(beni_servizi, "DettaglioLinee")
        _sub(detail, "NumeroLinea", str(index))
        _sub(detail, "Descrizione", line.description)
        _sub(detail, "Quantita", "1.00")
        _sub(detail, "PrezzoUnitario", str(line.amount))
        _sub(detail, "PrezzoTotale", str(line.amount))
        _sub(detail, "AliquotaIVA", "0.00")
        _sub(detail, "Natura", line.nature)
        if s.other_data_type:
            _sub(_sub(detail, "AltriDatiGestionali"), "TipoDato", s.other_data_type)

    by_nature: OrderedDict[str, Decimal] = OrderedDict()
    for line in lines:
        by_nature[line.nature] = by_nature.get(line.nature, Decimal("0.00")) + line.amount
    for nature, amount in by_nature.items():
        riepilogo = _sub(beni_servizi, "DatiRiepilogo")
        _sub(riepilogo, "AliquotaIVA", "0.00")
        _sub(riepilogo, "Natura", nature)
        _sub(riepilogo, "ImponibileImporto", str(amount))
        _sub(riepilogo, "Imposta", "0.00")
        if nature == s.vat_nature:
            _optional(riepilogo, "RiferimentoNormativo", s.vat_reference)

    pagamento = _sub(body, "DatiPagamento")
    _sub(pagamento, "CondizioniPagamento", s.payment_terms)
    dettaglio = _sub(pagamento, "DettaglioPagamento")
    _sub(dettaglio, "ModalitaPagamento", s.payment_method)
    due = data.invoice_date + datetime.timedelta(days=s.payment_due_days)
    _sub(dettaglio, "DataScadenzaPagamento", due.isoformat())
    _sub(dettaglio, "ImportoPagamento", str(total))
    _optional(dettaglio, "IstitutoFinanziario", s.bank_name)
    _optional(dettaglio, "IBAN", s.iban)
    _optional(dettaglio, "BIC", s.bic)

    if s.attach_pdf and data.pdf:
        allegati = _sub(body, "Allegati")
        _sub(allegati, "NomeAttachment", data.pdf_filename or "invoice.pdf")
        _sub(allegati, "FormatoAttachment", "PDF")
        _sub(allegati, "Attachment", base64.b64encode(data.pdf).decode("ascii"))


def _check_text(root: ET.Element) -> list[str]:
    issues = []
    for element in root.iter():
        text = element.text or ""
        if element.tag == "Attachment" or not text.strip():
            continue
        limit = MAX_LENGTHS.get(element.tag)
        if limit and len(text) > limit:
            issues.append(f"{element.tag} is {len(text)} characters, the limit is {limit}: '{text[:40]}…'")
        if any(ord(ch) > 0xFF for ch in text):
            issues.append(f"{element.tag} has characters SdI does not accept (outside Latin-1): '{text[:40]}'")
    return issues
