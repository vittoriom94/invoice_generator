"""Read a FatturaPA XML back into plain values for the review page.

The review page shows what the XML file says, not what the settings say, so what you check is
exactly what you would upload to Aruba.
"""

import hashlib
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

# Labels for the codes this app writes, as Aruba's panel shows them.
CODE_LABELS = {
    "TD01": "Fattura",
    "TD04": "Nota di credito",
    "TD05": "Nota di debito",
    "TD06": "Parcella",
    "RF01": "Ordinario",
    "RF19": "Forfettario (art. 1, c. 54-89, L. 190/2014)",
    "N1": "Escluse ex art. 15",
    "N2.1": "Non soggette, artt. 7-7septies DPR 633/72",
    "N2.2": "Non soggette, altri casi",
    "N3.2": "Non imponibili, cessioni intracomunitarie",
    "N4": "Esenti",
    "TP01": "Pagamento a rate",
    "TP02": "Pagamento completo",
    "TP03": "Anticipo",
    "MP01": "Contanti",
    "MP02": "Assegno",
    "MP05": "Bonifico",
    "MP08": "Carta di pagamento",
    "FPR12": "Fattura verso privati",
}


def label(code: str | None) -> str:
    return CODE_LABELS.get(code or "", "")


def xml_fingerprint(xml: bytes) -> str:
    """Identifies one exact XML file, so a check result can be tied to the file it checked."""
    return hashlib.sha256(xml).hexdigest()


@dataclass
class Party:
    name: str = ""
    vat: str = ""
    tax_code: str = ""
    tax_regime: str = ""
    address: str = ""
    email: str = ""


@dataclass
class ReviewLine:
    number: str
    description: str
    quantity: str
    unit_price: str
    total: str
    vat_rate: str
    nature: str
    other_data: list[str] = field(default_factory=list)


@dataclass
class Summary:
    vat_rate: str
    nature: str
    taxable: str
    tax: str
    reference: str


@dataclass
class Payment:
    terms: str = ""
    method: str = ""
    due_date: str = ""
    amount: str = ""
    bank: str = ""
    iban: str = ""
    bic: str = ""


@dataclass
class Attachment:
    name: str
    format: str
    size_bytes: int


@dataclass
class Review:
    format: str
    transmitter: str
    progressivo: str
    recipient_code: str
    recipient_pec: str
    supplier: Party
    client: Party
    document_type: str
    currency: str
    date: str
    number: str
    total: str
    causale: str
    stamp_duty: str
    lines: list[ReviewLine]
    summaries: list[Summary]
    payment: Payment
    attachments: list[Attachment]


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _strip_namespaces(root: ET.Element) -> ET.Element:
    for element in root.iter():
        element.tag = _local(element.tag)
    return root


def _text(parent: ET.Element | None, path: str) -> str:
    if parent is None:
        return ""
    found = parent.find(path)
    return (found.text or "").strip() if found is not None else ""


def _vat(parent: ET.Element | None) -> str:
    country, code = _text(parent, "IdFiscaleIVA/IdPaese"), _text(parent, "IdFiscaleIVA/IdCodice")
    return f"{country}{code}" if code else ""


def _address(sede: ET.Element | None) -> str:
    if sede is None:
        return ""
    city = " ".join(p for p in (_text(sede, "CAP"), _text(sede, "Comune")) if p)
    province = _text(sede, "Provincia")
    city = f"{city} ({province})" if province else city
    return ", ".join(p for p in (_text(sede, "Indirizzo"), city, _text(sede, "Nazione")) if p)


def _party(element: ET.Element | None) -> Party:
    if element is None:
        return Party()
    data = element.find("DatiAnagrafici")
    anagrafica = data.find("Anagrafica") if data is not None else None
    name = _text(anagrafica, "Denominazione") or " ".join(
        p for p in (_text(anagrafica, "Nome"), _text(anagrafica, "Cognome")) if p)
    return Party(
        name=name,
        vat=_vat(data),
        tax_code=_text(data, "CodiceFiscale"),
        tax_regime=_text(data, "RegimeFiscale"),
        address=_address(element.find("Sede")),
        email=_text(element, "Contatti/Email"),
    )


def parse(xml: bytes) -> Review:
    """Parse one FatturaPA file with a single body. Raises ET.ParseError on malformed XML."""
    root = _strip_namespaces(ET.fromstring(xml))
    header = root.find("FatturaElettronicaHeader")
    body = root.find("FatturaElettronicaBody")
    transmission = header.find("DatiTrasmissione") if header is not None else None
    document = body.find("DatiGenerali/DatiGeneraliDocumento") if body is not None else None
    goods = body.find("DatiBeniServizi") if body is not None else None

    stamp = ""
    if document is not None and document.find("DatiBollo") is not None:
        stamp = _text(document, "DatiBollo/ImportoBollo") or "yes"

    lines = [
        ReviewLine(
            number=_text(d, "NumeroLinea"),
            description=_text(d, "Descrizione"),
            quantity=_text(d, "Quantita"),
            unit_price=_text(d, "PrezzoUnitario"),
            total=_text(d, "PrezzoTotale"),
            vat_rate=_text(d, "AliquotaIVA"),
            nature=_text(d, "Natura"),
            other_data=[
                " ".join(p for p in (_text(o, "TipoDato"), _text(o, "RiferimentoTesto"),
                                     _text(o, "RiferimentoNumero")) if p)
                for o in d.findall("AltriDatiGestionali")
            ],
        )
        for d in (goods.findall("DettaglioLinee") if goods is not None else [])
    ]
    summaries = [
        Summary(_text(r, "AliquotaIVA"), _text(r, "Natura"), _text(r, "ImponibileImporto"),
                _text(r, "Imposta"), _text(r, "RiferimentoNormativo"))
        for r in (goods.findall("DatiRiepilogo") if goods is not None else [])
    ]

    pagamento = body.find("DatiPagamento") if body is not None else None
    detail = pagamento.find("DettaglioPagamento") if pagamento is not None else None
    payment = Payment(
        terms=_text(pagamento, "CondizioniPagamento"),
        method=_text(detail, "ModalitaPagamento"),
        due_date=_text(detail, "DataScadenzaPagamento"),
        amount=_text(detail, "ImportoPagamento"),
        bank=_text(detail, "IstitutoFinanziario"),
        iban=_text(detail, "IBAN"),
        bic=_text(detail, "BIC"),
    )

    attachments = []
    for a in body.findall("Allegati") if body is not None else []:
        encoded = _text(a, "Attachment")
        size = len(encoded) * 3 // 4 - encoded.count("=", -2) if encoded else 0
        attachments.append(Attachment(_text(a, "NomeAttachment"), _text(a, "FormatoAttachment"), size))

    return Review(
        format=_text(transmission, "FormatoTrasmissione") or root.get("versione", ""),
        transmitter=_vat_like(transmission),
        progressivo=_text(transmission, "ProgressivoInvio"),
        recipient_code=_text(transmission, "CodiceDestinatario"),
        recipient_pec=_text(transmission, "PECDestinatario"),
        supplier=_party(header.find("CedentePrestatore") if header is not None else None),
        client=_party(header.find("CessionarioCommittente") if header is not None else None),
        document_type=_text(document, "TipoDocumento"),
        currency=_text(document, "Divisa"),
        date=_text(document, "Data"),
        number=_text(document, "Numero"),
        total=_text(document, "ImportoTotaleDocumento"),
        causale="".join((c.text or "") for c in document.findall("Causale")) if document is not None else "",
        stamp_duty=stamp,
        lines=lines,
        summaries=summaries,
        payment=payment,
        attachments=attachments,
    )


def _vat_like(transmission: ET.Element | None) -> str:
    country = _text(transmission, "IdTrasmittente/IdPaese")
    code = _text(transmission, "IdTrasmittente/IdCodice")
    return f"{country}{code}" if code else ""
