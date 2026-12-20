"""E-invoice draft pages (/einvoices). The e-invoice settings are on /settings (settings_routes.py)."""

import xml.etree.ElementTree as ET

import fastapi
import httpx
from fastapi.responses import Response

import aruba
import einvoice_service
import fatturapa_view
import storage
from web import flash as _flash
from web import redirect as _redirect
from web import templates

router = fastapi.APIRouter()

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
