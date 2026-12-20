"""Pages for e-invoice settings (/settings) and drafts (/einvoices)."""

import urllib.parse
import xml.etree.ElementTree as ET

import fastapi
import httpx
from fastapi.responses import RedirectResponse, Response
from pydantic import ValidationError
from starlette.templating import Jinja2Templates

import aruba
import einvoice_service
import fatturapa_view
import storage
from models.einvoice import EInvoiceSettings

router = fastapi.APIRouter()
templates = Jinja2Templates(directory="../templates")

# (section, [(field, label, kind, hint)]); kind is text, number or checkbox
SETTINGS_FORM = [
    ("Fornitore (you)", [
        ("supplier_first_name", "First name", "text", ""),
        ("supplier_last_name", "Last name", "text", ""),
        ("supplier_vat_country", "VAT country", "text", "IT"),
        ("supplier_vat_number", "P.IVA", "text", "Digits only, without IT"),
        ("supplier_tax_code", "Codice fiscale", "text", ""),
        ("tax_regime", "Regime fiscale", "text", "RF19 = forfettario"),
        ("supplier_address", "Address", "text", "Street and number"),
        ("supplier_zip", "CAP", "text", ""),
        ("supplier_city", "City", "text", ""),
        ("supplier_province", "Province", "text", "Two letters, e.g. SA"),
        ("supplier_country", "Country", "text", "IT"),
        ("supplier_email", "Email", "text", "Optional"),
    ]),
    ("Cliente", [
        ("client_name", "Company name", "text", ""),
        ("client_vat_country", "Tax ID country", "text", "e.g. US"),
        ("client_vat_code", "Tax ID", "text", "Without the country prefix"),
        ("client_address", "Address", "text", ""),
        ("client_zip", "CAP", "text", "00000 for foreign clients"),
        ("client_city", "City", "text", ""),
        ("client_province", "Province", "text", "Leave empty for foreign clients"),
        ("client_country", "Country", "text", "e.g. US"),
        ("recipient_code", "Codice destinatario", "text", "XXXXXXX for foreign clients"),
    ]),
    ("Documento", [
        ("number_format", "Number format", "text", "{number}, {yy}, {yyyy}; e.g. FPR {number}/{yy}"),
        ("next_number", "Next number", "number", "Used by the next new draft"),
        ("next_number_year", "Next number is for year", "number", "A new year restarts from 1"),
        ("document_type", "Tipo documento", "text", "TD01 = fattura"),
        ("line_description", "Line description", "text", "{start}, {end} as dd/mm/yyyy, {month} as mm/yyyy"),
        ("vat_nature", "Natura IVA", "text", "N2.1 = non soggette, artt. 7-7septies"),
        ("vat_reference", "Riferimento normativo", "text", "Shown in the VAT summary"),
        ("reimbursement_vat_nature", "Natura IVA for reimbursement lines", "text", ""),
        ("causale", "Causale", "text", ""),
        ("other_data_type", "Altri dati gestionali: tipo dato", "text", "Optional, e.g. INVCONT"),
        ("stamp_duty", "Marca da bollo (virtual)", "checkbox", ""),
        ("stamp_duty_amount", "Bollo amount", "number", "2.00"),
        ("attach_pdf", "Attach the PDF to the XML", "checkbox", ""),
        ("transmitter_id", "IdTrasmittente", "text", "Aruba PEC: 01879020517"),
    ]),
    ("Pagamento", [
        ("payment_terms", "Condizioni", "text", "TP02 = unica soluzione"),
        ("payment_method", "Modalità", "text", "MP05 = bonifico"),
        ("payment_due_days", "Due after (days)", "number", "0 = same day as the invoice"),
        ("bank_name", "Bank", "text", ""),
        ("iban", "IBAN", "text", ""),
        ("bic", "BIC", "text", "Optional"),
    ]),
]
CHECKBOXES = [name for _, fields in SETTINGS_FORM for name, _, kind, _ in fields if kind == "checkbox"]


def _redirect(path: str, message: str, kind: str = "ok") -> RedirectResponse:
    query = urllib.parse.urlencode({"msg": message, "kind": kind})
    return RedirectResponse(f"{path}?{query}", status_code=303)


def _flash(request: fastapi.Request) -> dict | None:
    message = request.query_params.get("msg")
    return {"text": message, "kind": request.query_params.get("kind", "ok")} if message else None


@router.get("/settings")
def settings_page(request: fastapi.Request):
    settings, saved = einvoice_service.current_settings()
    return templates.TemplateResponse(request, "settings.html", {
        "form": SETTINGS_FORM, "values": settings.model_dump(), "errors": {}, "saved": saved,
        "missing": settings.missing_fields(), "flash": _flash(request),
    })


@router.post("/settings")
async def save_settings(request: fastapi.Request):
    form = dict(await request.form())
    for name in CHECKBOXES:
        form[name] = name in form
    try:
        settings = EInvoiceSettings.model_validate(form)
    except ValidationError as exc:
        errors = {str(e["loc"][0]): e["msg"] for e in exc.errors()}
        return templates.TemplateResponse(request, "settings.html", {
            "form": SETTINGS_FORM, "values": form, "errors": errors, "saved": False, "missing": [],
            "flash": {"text": "Not saved: fix the highlighted fields", "kind": "error"},
        }, status_code=400)
    storage.save_einvoice_settings(settings)
    return _redirect("/settings", "Settings saved. Drafts keep their XML until you rebuild them.")


@router.get("/einvoices")
def einvoices_page(request: fastapi.Request):
    settings, saved = einvoice_service.current_settings()
    drafts = storage.list_drafts()
    return templates.TemplateResponse(request, "einvoices.html", {
        "drafts": drafts, "check_states": {d.id: check_state(d) for d in drafts}, "aruba_configured": aruba.configured(),
        "aruba_environment": _safe_environment(), "settings_saved": saved,
        "missing": settings.missing_fields(), "flash": _flash(request),
    })


def _safe_environment() -> str:
    try:
        return aruba.environment()
    except aruba.ArubaError as exc:
        return str(exc)


async def _back(request: fastapi.Request, draft_id: int) -> str:
    """Where an action returns to: the review page if it was used from there, else the list."""
    back = (await request.form()).get("back")
    return f"/einvoices/{draft_id}" if back == "review" else "/einvoices"


def check_state(draft: storage.Draft) -> str:
    """none, passed, failed, or stale (the XML changed after the check)."""
    result = draft.check_result
    if not result:
        return "none"
    if not draft.xml or result.get("xml_sha256") != fatturapa_view.xml_fingerprint(draft.xml):
        return "stale"
    return "passed" if result.get("ok") else "failed"


def _draft_or_404(draft_id: int) -> storage.Draft:
    draft = storage.get_draft(draft_id)
    if draft is None:
        raise fastapi.HTTPException(status_code=404, detail="Draft not found")
    return draft


@router.get("/einvoices/{draft_id}/xml")
def download_xml(draft_id: int):
    draft = _draft_or_404(draft_id)
    if not draft.xml:
        raise fastapi.HTTPException(status_code=404, detail="This draft has no XML yet")
    return Response(draft.xml, media_type="application/xml",
                    headers={"Content-Disposition": f'attachment; filename="{draft.filename}"'})


@router.get("/einvoices/{draft_id}/pdf")
def view_pdf(draft_id: int):
    draft = _draft_or_404(draft_id)
    if not draft.pdf:
        raise fastapi.HTTPException(status_code=404, detail="This draft has no PDF")
    name = draft.pdf_filename or "invoice.pdf"
    return Response(draft.pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{name}"'})


@router.get("/einvoices/{draft_id}")
def review_page(request: fastapi.Request, draft_id: int):
    draft = _draft_or_404(draft_id)
    review, parse_error = None, None
    if draft.xml:
        try:
            review = fatturapa_view.parse(draft.xml)
        except ET.ParseError as exc:
            parse_error = str(exc)
    state = check_state(draft)
    configured = aruba.configured()
    return templates.TemplateResponse(request, "einvoice_review.html", {
        "d": draft, "review": review, "parse_error": parse_error, "label": fatturapa_view.label,
        "check_state": state, "aruba_configured": configured, "aruba_environment": _safe_environment(),
        "ready": draft.status == "draft" and review is not None and not draft.issues
                 and (state == "passed" or not configured),
        "flash": _flash(request),
    })


@router.post("/einvoices/{draft_id}/rebuild")
async def rebuild(draft_id: int, request: fastapi.Request):
    _draft_or_404(draft_id)
    back = await _back(request, draft_id)
    if not einvoice_service.rebuild_draft(draft_id):
        return _redirect(back, "Only drafts not marked as sent can be rebuilt", "error")
    return _redirect(back, "Draft rebuilt from the current settings. Check it again before sending.")


@router.post("/einvoices/{draft_id}/check")
async def check_with_aruba(draft_id: int, request: fastapi.Request):
    draft = _draft_or_404(draft_id)
    back = await _back(request, draft_id)
    if not draft.xml:
        return _redirect(back, "This draft has no XML to check", "error")
    try:
        result = await aruba.check_invoice(draft.xml)
    except (aruba.ArubaError, httpx.HTTPError, KeyError, ValueError) as exc:
        return _redirect(back, f"Aruba check failed: {exc}", "error")
    result["xml_sha256"] = fatturapa_view.xml_fingerprint(draft.xml)
    storage.update_draft(draft_id, check_result=result)
    if result["ok"]:
        return _redirect(back, f"{draft.display_number}: Aruba found no errors (nothing was sent)")
    return _redirect(back, f"{draft.display_number}: Aruba reported {result['error_code']}", "error")


@router.post("/einvoices/{draft_id}/status")
async def set_status(draft_id: int, request: fastapi.Request):
    _draft_or_404(draft_id)
    status = (await request.form()).get("status")
    if status not in ("draft", "sent"):
        raise fastapi.HTTPException(status_code=400, detail="status must be draft or sent")
    storage.update_draft(draft_id, status=status)
    back = await _back(request, draft_id)
    return _redirect(back, "Marked as sent" if status == "sent" else "Moved back to drafts")


@router.post("/einvoices/{draft_id}/delete")
def delete(draft_id: int):
    _draft_or_404(draft_id)
    if not storage.delete_draft(draft_id):
        return _redirect("/einvoices", "Invoices marked as sent cannot be deleted", "error")
    return _redirect("/einvoices", "Draft deleted. Its number is free again: adjust Next number if needed.")
