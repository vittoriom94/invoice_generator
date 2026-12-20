"""The Settings page (/settings): every setting of the app, stored in the database.

One page with a sidebar of sections. Each section is its own form and saves on its own, so a
mistake in one never blocks another.
"""

import copy

import fastapi
from pydantic import ValidationError

import config
import einvoice_service
import storage
import vault
from models.einvoice import EInvoiceSettings
from web import flash, redirect, templates

router = fastapi.APIRouter()

# A field is (name, label, kind, hint); kind is text, number, checkbox or password.
# Config fields use dotted paths into the config document, e.g. employee.address.city.


def _address(prefix: str) -> list[tuple[str, str, str, str]]:
    return [
        (f"{prefix}.address.street", "Street", "text", ""),
        (f"{prefix}.address.zip_code", "ZIP / CAP", "text", ""),
        (f"{prefix}.address.city", "City", "text", ""),
        (f"{prefix}.address.state", "State / province", "text", ""),
        (f"{prefix}.address.country", "Country", "text", ""),
    ]


# (id, title, description, fields)
CONFIG_SECTIONS = [
    ("you", "You", "The sender on every invoice.", [
        ("employee.name", "First name", "text", ""),
        ("employee.surname", "Last name", "text", ""),
        ("employee.email", "Email", "text", "Also the Gmail account the email plugin uses"),
        ("employee.phone", "Phone", "text", ""),
        ("employee.vat_number", "VAT number", "text", ""),
        *_address("employee"),
    ]),
    ("employer", "Employer", "Who the invoice is addressed to.", [
        ("employer.company", "Company", "text", ""),
        ("employer.name", "Contact name", "text", ""),
        *_address("employer"),
    ]),
    ("bank", "Bank", "Payment details printed on the invoice.", [
        ("employee.bank.name", "Bank name", "text", ""),
        ("employee.bank.account", "Account / IBAN", "text", ""),
        ("employee.bank.routing", "Routing / BIC", "text", ""),
    ]),
    ("invoice", "Invoice defaults", "", [
        ("default_currency", "Currency", "text", "ISO 4217 code, e.g. EUR"),
        ("default_invoice_amount", "Monthly amount", "number", "A partial month is prorated by days"),
    ]),
]

# plugin name -> (title, description, fields inside its config)
PLUGINS = {
    "reimbursement_form": ("Reimbursement form", "Fills in a PDF form when there are reimbursements and attaches it to the email.",
                           [("pdf_path", "Form PDF path", "text", "Relative to the app folder")]),
    "email": ("Email", "Emails the invoice from your Gmail account. The password is under Passwords.",
              [("send", "Send right away (otherwise it saves a Gmail draft)", "checkbox", ""),
               ("recipient", "Recipient", "text", "")]),
    "einvoice": ("E-invoice", "Saves a FatturaPA draft on the E-invoices page for each invoice.", []),
}

# (id, title, fields) for the e-invoice settings, saved together as one form.
EINVOICE_SECTIONS = [
    ("einvoice-supplier", "Fornitore (you)", [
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
    ("einvoice-client", "Cliente", [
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
    ("einvoice-document", "Documento", [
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
    ("einvoice-payment", "Pagamento", [
        ("payment_terms", "Condizioni", "text", "TP02 = unica soluzione"),
        ("payment_method", "Modalità", "text", "MP05 = bonifico"),
        ("payment_due_days", "Due after (days)", "number", "0 = same day as the invoice"),
        ("bank_name", "Bank", "text", ""),
        ("iban", "IBAN", "text", ""),
        ("bic", "BIC", "text", "Optional"),
    ]),
]
EINVOICE_CHECKBOXES = [n for _, _, fields in EINVOICE_SECTIONS for n, _, kind, _ in fields if kind == "checkbox"]


def sidebar() -> list[tuple[str, str, list[tuple[str, str]]]]:
    """(group, [(anchor, title)]) for the page's side navigation."""
    return [
        ("General", [(sid, title) for sid, title, _, _ in CONFIG_SECTIONS]),
        ("Integrations", [("plugins", "Plugins"), ("passwords", "Passwords and Aruba")]),
        ("E-invoice", [(sid, title) for sid, title, _ in EINVOICE_SECTIONS]),
    ]


def get_path(data: dict, path: str):
    for part in path.split("."):
        if not isinstance(data, dict):
            return ""
        data = data.get(part, "")
    return data


def set_path(data: dict, path: str, value):
    *parents, last = path.split(".")
    for part in parents:
        data = data.setdefault(part, {})
    data[last] = value


def _errors(exc: ValidationError) -> dict[str, str]:
    return {".".join(str(p) for p in e["loc"]): e["msg"] for e in exc.errors()}


def _plugin_rows(data: dict) -> list[dict]:
    """Known plugins first, in order; plugins the page does not know about are kept but not shown."""
    def order(plugin: dict) -> int:
        try:
            return int(plugin.get("order", 0))
        except (TypeError, ValueError):  # an invalid value being shown back after a failed save
            return 0

    rows = []
    for plugin in sorted(data.get("plugins", []), key=order):
        if plugin.get("name") in PLUGINS:
            title, description, fields = PLUGINS[plugin["name"]]
            rows.append({**plugin, "title": title, "description": description, "fields": fields})
    return rows


def render(request: fastapi.Request, *, status_code: int = 200, posted: str = "", values: dict | None = None,
           errors: dict | None = None, message: dict | None = None):
    data, config_saved = config.config_data()
    einvoice, einvoice_saved = einvoice_service.current_settings()
    config_values = {name: get_path(data, name) for _, _, _, fields in CONFIG_SECTIONS for name, *_ in fields}
    einvoice_values = einvoice.model_dump()
    if posted == "einvoice":
        einvoice_values = values or {}
    elif posted and values is not None:
        config_values.update(values)
    plugin_rows = _plugin_rows(data)
    if posted == "plugins" and values is not None:
        plugin_rows = values["rows"]
    return templates.TemplateResponse(request, "settings.html", {
        "sidebar": sidebar(),
        "config_sections": CONFIG_SECTIONS, "config_values": config_values, "config_saved": config_saved,
        "plugins": plugin_rows,
        "secrets": [(name, label, vault.status(name)) for name, label in vault.SECRETS.items()],
        "vault_problem": vault.problem(), "key_env": vault.KEY_ENV,
        "aruba": config.aruba_settings(), "aruba_environments": config.ARUBA_ENVIRONMENTS,
        "einvoice_sections": EINVOICE_SECTIONS, "einvoice_values": einvoice_values,
        "einvoice_saved": einvoice_saved, "einvoice_missing": einvoice.missing_fields(),
        "posted": posted, "errors": errors or {},
        # The message is shown inside the section it is about, not at the top of this long page.
        "flash": None, "notice": message or flash(request),
        "notice_at": _anchor(posted) if posted else request.query_params.get("at", ""),
    }, status_code=status_code)


def _anchor(posted: str) -> str:
    return EINVOICE_SECTIONS[0][0] if posted == "einvoice" else posted


def _not_saved(request, section: str, values, errors):
    return render(request, status_code=400, posted=section, values=values, errors=errors,
                  message={"text": "Not saved: fix the highlighted fields", "kind": "error"})


@router.get("/settings")
def settings_page(request: fastapi.Request):
    return render(request)


@router.post("/settings/einvoice")
async def save_einvoice(request: fastapi.Request):
    form = dict(await request.form())
    for name in EINVOICE_CHECKBOXES:
        form[name] = name in form
    try:
        settings = EInvoiceSettings.model_validate(form)
    except ValidationError as exc:
        return _not_saved(request, "einvoice", form, _errors(exc))
    storage.save_einvoice_settings(settings)
    return redirect("/settings", "E-invoice settings saved. Drafts keep their XML until you rebuild them.",
                    fragment=EINVOICE_SECTIONS[0][0])


@router.post("/settings/plugins")
async def save_plugins(request: fastapi.Request):
    form = await request.form()
    data, _ = config.config_data()
    data = copy.deepcopy(data)
    for plugin in data.get("plugins", []):
        name = plugin.get("name")
        if name not in PLUGINS:
            continue
        plugin["enabled"] = f"plugins.{name}.enabled" in form
        plugin["order"] = form.get(f"plugins.{name}.order", plugin.get("order", 0))
        plugin_config = plugin.setdefault("config", {})
        for field, _, kind, _ in PLUGINS[name][2]:
            key = f"plugins.{name}.config.{field}"
            plugin_config[field] = key in form if kind == "checkbox" else form.get(key, "")
    try:
        config.save_config_data(data)
    except ValidationError as exc:
        errors = {}
        for e in exc.errors():  # loc is ("plugins", index, ...): name the field by plugin name instead
            loc = list(e["loc"])
            if len(loc) > 2 and loc[0] == "plugins" and isinstance(loc[1], int):
                loc[1] = data["plugins"][loc[1]].get("name", loc[1])
            errors[".".join(str(p) for p in loc)] = e["msg"]
        return _not_saved(request, "plugins", {"rows": _plugin_rows(data)}, errors)
    return redirect("/settings", "Plugins saved", fragment="plugins")


@router.post("/settings/passwords")
async def save_passwords(request: fastapi.Request):
    form = await request.form()
    errors = {}
    environment = form.get("aruba.environment", "production")
    try:
        config.save_aruba_settings(form.get("aruba.username", ""), environment)
    except ValueError as exc:
        errors["aruba.environment"] = str(exc)
    changed = []
    for name in vault.SECRETS:
        try:
            if form.get(f"secret.{name}.clear"):
                vault.clear(name)
                changed.append(f"{vault.SECRETS[name]} removed")
            elif value := form.get(f"secret.{name}", ""):
                vault.set_secret(name, value)
                changed.append(f"{vault.SECRETS[name]} saved, encrypted")
        except vault.VaultError as exc:
            errors[f"secret.{name}"] = str(exc)
    if errors:
        return _not_saved(request, "passwords", None, errors)
    return redirect("/settings", "; ".join(["Saved", *changed]), fragment="passwords")


@router.post("/settings/{section_id}")
async def save_config_section(section_id: str, request: fastapi.Request):
    section = next((s for s in CONFIG_SECTIONS if s[0] == section_id), None)
    if section is None:
        raise fastapi.HTTPException(status_code=404, detail="No such settings section")
    form = await request.form()
    data, _ = config.config_data()
    data = copy.deepcopy(data)
    values = {}
    for name, _, kind, _ in section[3]:
        value = form.get(name, "").strip()
        values[name] = value
        set_path(data, name, value)
    try:
        config.save_config_data(data)
    except ValidationError as exc:
        return _not_saved(request, section_id, values, _errors(exc))
    return redirect("/settings", f"{section[1]} saved", fragment=section_id)
