"""Reads and writes for settings documents and e-invoice drafts (see db.py for the tables)."""

import sqlalchemy as sa
from sqlalchemy.orm import Session

import db
from models.einvoice import EInvoiceSettings

Draft = db.EInvoiceDraft

EINVOICE_SETTINGS_KEY = "einvoice"


# ---------- settings documents ----------


def get_setting(key: str) -> dict | None:
    with db.session() as s:
        row = s.get(db.Setting, key)
        return dict(row.value) if row else None


def save_setting(key: str, value: dict, s: Session | None = None):
    if s is None:
        with db.session() as own:
            return save_setting(key, value, own)
    row = s.get(db.Setting, key)
    if row:
        row.value = value
    else:
        s.add(db.Setting(key=key, value=value))


def get_einvoice_settings() -> EInvoiceSettings | None:
    """Saved settings, or None if the e-invoice settings were never saved."""
    value = get_setting(EINVOICE_SETTINGS_KEY)
    return EInvoiceSettings.model_validate(value) if value is not None else None


def save_einvoice_settings(settings: EInvoiceSettings, s: Session | None = None):
    save_setting(EINVOICE_SETTINGS_KEY, settings.model_dump(mode="json"), s)


# ---------- drafts ----------


def list_drafts() -> list[Draft]:
    with db.session() as s:
        return list(s.scalars(sa.select(Draft).order_by(Draft.year.desc(), Draft.number.desc())))


def get_draft(draft_id: int) -> Draft | None:
    with db.session() as s:
        return s.get(Draft, draft_id)


def find_open_draft(period_start, period_end) -> Draft | None:
    """A not-yet-sent draft for the same period, so regenerating reuses its number."""
    with db.session() as s:
        return s.scalars(
            sa.select(Draft)
            .where(Draft.period_start == period_start, Draft.period_end == period_end, Draft.status == "draft")
            .order_by(Draft.id.desc())
            .limit(1)
        ).first()


def next_free_number(s: Session, settings: EInvoiceSettings, year: int) -> int:
    """The counter's number for `year`, skipping numbers drafts already use. Does not move the counter."""
    number = settings.next_number if settings.next_number_year == year else 1
    taken = set(s.scalars(sa.select(Draft.number).where(Draft.year == year)))
    while number in taken:
        number += 1
    return number


def reserve_number(s: Session, settings: EInvoiceSettings, year: int) -> int:
    """Take the next invoice number for `year` and advance the counter in the saved settings."""
    number = next_free_number(s, settings, year)
    settings.next_number = number + 1
    settings.next_number_year = year
    save_einvoice_settings(settings, s)
    return number


def insert_draft(s: Session, **fields) -> int:
    draft = Draft(**fields)
    s.add(draft)
    s.flush()
    return draft.id


def update_draft(draft_id: int, s: Session | None = None, **fields):
    if s is None:
        with db.session() as own:
            return update_draft(draft_id, own, **fields)
    draft = s.get(Draft, draft_id)
    if draft is not None:
        for name, value in fields.items():
            setattr(draft, name, value)


def delete_draft(draft_id: int) -> bool:
    """Delete a draft that was not marked as sent. Returns False if nothing was deleted."""
    with db.session() as s:
        result = s.execute(sa.delete(Draft).where(Draft.id == draft_id, Draft.status == "draft"))
        return result.rowcount > 0
