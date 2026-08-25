import json
import os
from contextlib import contextmanager
from datetime import datetime
from threading import Lock

from dotenv import load_dotenv
from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


load_dotenv()

DEFAULT_DATABASE_URL = (
    "postgresql+psycopg://agent_excel:agent_excel_dev@localhost:5433/agent_excel"
)
JSON_DATA = JSON().with_variant(JSONB, "postgresql")


class DatabaseUnavailableError(RuntimeError):
    pass


class Base(DeclarativeBase):
    pass


class WorkbookConfiguration(Base):
    __tablename__ = "workbook_configurations"

    fingerprint: Mapped[str] = mapped_column(String(64), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSON_DATA, nullable=False)


class ConversationSessionRecord(Base):
    __tablename__ = "conversation_sessions"

    session_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    file_name: Mapped[str] = mapped_column(String(512), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    __table_args__ = (
        Index("ix_sessions_file_updated", "file_name", "updated_at"),
    )


class ConversationExchangeRecord(Base):
    __tablename__ = "conversation_exchanges"

    exchange_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("conversation_sessions.session_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    payload: Mapped[dict] = mapped_column(JSON_DATA, nullable=False)

    __table_args__ = (
        Index("ux_exchanges_session_position", "session_id", "position", unique=True),
    )


class AlertRuleRecord(Base):
    __tablename__ = "alert_rules"

    alert_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    alert_type: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    payload: Mapped[dict] = mapped_column(JSON_DATA, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class AnnotationRecord(Base):
    __tablename__ = "annotations"

    annotation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    file_name: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    target_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target: Mapped[dict] = mapped_column(JSON_DATA, nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSON_DATA, nullable=False)


class SharedReportRecord(Base):
    __tablename__ = "shared_reports"

    report_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    file_name: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    payload: Mapped[dict] = mapped_column(JSON_DATA, nullable=False)


_engine = None
_engine_url = None
_schema_ready = False
_initialization_lock = Lock()


def get_database_url():
    return os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)


def get_engine():
    global _engine, _engine_url, _schema_ready

    database_url = get_database_url()
    if _engine is None or _engine_url != database_url:
        if _engine is not None:
            _engine.dispose()
        _engine = create_engine(database_url, pool_pre_ping=True)
        _engine_url = database_url
        _schema_ready = False
    return _engine


def reset_database_state():
    global _engine, _engine_url, _schema_ready

    if _engine is not None:
        _engine.dispose()
    _engine = None
    _engine_url = None
    _schema_ready = False


def json_safe(value):
    return json.loads(json.dumps(value, ensure_ascii=False, default=str))


def parse_datetime(value, default=None):
    if isinstance(value, datetime):
        return value
    if value:
        try:
            return datetime.fromisoformat(str(value))
        except ValueError:
            pass
    return default or datetime.now()


def format_datetime(value, separator=" "):
    if not value:
        return ""
    return value.isoformat(sep=separator, timespec="seconds")


def initialize_database():
    global _schema_ready

    if _schema_ready:
        return None

    with _initialization_lock:
        if _schema_ready:
            return None
        try:
            engine = get_engine()
            Base.metadata.create_all(engine)
            _schema_ready = True
            return None
        except SQLAlchemyError as error:
            raise DatabaseUnavailableError(
                "PostgreSQL est indisponible. Demarrez-le avec "
                "'docker compose up -d postgres', puis relancez l'application."
            ) from error


@contextmanager
def database_session():
    initialize_database()
    try:
        with Session(get_engine()) as database:
            yield database
            database.commit()
    except SQLAlchemyError as error:
        raise DatabaseUnavailableError(
            "La communication avec PostgreSQL a echoue."
        ) from error
