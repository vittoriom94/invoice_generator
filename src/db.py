"""Database: SQLAlchemy models, engine and sessions.

DATABASE_URL picks the database. In Docker it is the Postgres service from docker-compose.yml;
without it (local runs, tests) the app uses a SQLite file in ../data so it starts with no setup.
Schema changes go through Alembic (migrations/), applied on startup by migrate().
"""

import datetime
import functools
import os
import pathlib
from contextlib import contextmanager
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

ROOT = pathlib.Path(__file__).resolve().parent.parent


def database_url() -> str:
    return os.getenv("DATABASE_URL") or f"sqlite:///{(ROOT / 'data' / 'invoice_generator.db').as_posix()}"


@functools.cache
def _engine(url: str) -> sa.Engine:
    if url.startswith("sqlite:///"):
        pathlib.Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    return sa.create_engine(url, pool_pre_ping=True)


def engine() -> sa.Engine:
    return _engine(database_url())


@functools.cache
def _sessionmaker(url: str) -> sessionmaker[Session]:
    # expire_on_commit=False: objects stay readable after the session closes (pages render them).
    return sessionmaker(_engine(url), expire_on_commit=False)


@contextmanager
def session():
    """One transaction: commits on success, rolls back on error."""
    with _sessionmaker(database_url())() as s, s.begin():
        yield s


def migrate():
    """Bring the schema up to date (alembic upgrade head)."""
    from alembic import command
    from alembic.config import Config

    cfg = Config()
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", database_url().replace("%", "%%"))
    command.upgrade(cfg, "head")


def now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


class Base(DeclarativeBase):
    pass


class Setting(Base):
    """A JSON document per key: "config" (invoice details and plugins), "einvoice", "aruba"."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(sa.String(50), primary_key=True)
    value: Mapped[dict] = mapped_column(sa.JSON)
    updated_at: Mapped[datetime.datetime] = mapped_column(sa.DateTime(timezone=True), default=now, onupdate=now)


class Secret(Base):
    """A password, encrypted with CONFIG_ENCRYPTION_KEY (see vault.py). Never stored in clear."""

    __tablename__ = "secrets"

    name: Mapped[str] = mapped_column(sa.String(50), primary_key=True)
    ciphertext: Mapped[str] = mapped_column(sa.Text)
    updated_at: Mapped[datetime.datetime] = mapped_column(sa.DateTime(timezone=True), default=now, onupdate=now)


class EInvoiceDraft(Base):
    __tablename__ = "einvoice_drafts"
    __table_args__ = (sa.UniqueConstraint("year", "number", name="uq_einvoice_drafts_year_number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    year: Mapped[int]
    number: Mapped[int]
    display_number: Mapped[str] = mapped_column(sa.String(40))
    period_start: Mapped[datetime.date]
    period_end: Mapped[datetime.date]
    invoice_date: Mapped[datetime.date]
    total: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2))
    salary: Mapped[Decimal] = mapped_column(sa.Numeric(12, 2))
    reimbursements: Mapped[list] = mapped_column(sa.JSON, default=list)  # [[name, amount], ...]
    pdf: Mapped[bytes | None] = mapped_column(sa.LargeBinary)
    pdf_filename: Mapped[str | None] = mapped_column(sa.String(255))
    filename: Mapped[str | None] = mapped_column(sa.String(100))
    xml: Mapped[bytes | None] = mapped_column(sa.LargeBinary)
    issues: Mapped[list] = mapped_column(sa.JSON, default=list)
    status: Mapped[str] = mapped_column(sa.String(10), default="draft")  # draft | sent
    check_result: Mapped[dict | None] = mapped_column(sa.JSON)
    created_at: Mapped[datetime.datetime] = mapped_column(sa.DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime.datetime] = mapped_column(sa.DateTime(timezone=True), default=now, onupdate=now)
