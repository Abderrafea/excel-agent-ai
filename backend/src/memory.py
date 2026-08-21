from datetime import datetime
from uuid import uuid4

from sqlalchemy import delete, select

from database import (
    AlertRuleRecord,
    AnnotationRecord,
    ConversationExchangeRecord,
    ConversationSessionRecord,
    database_session,
    format_datetime,
    json_safe,
    parse_datetime,
)


def current_time():
    return format_datetime(datetime.now())


def get_session_title(session):
    exchanges = session.get("exchanges", [])
    if not exchanges:
        return "Session sans question"
    return exchanges[-1].get("question", "Session sans question")


def prepare_session(session):
    session["title"] = get_session_title(session)
    return session


def _session_to_dict(database, record):
    exchanges = database.scalars(
        select(ConversationExchangeRecord)
        .where(ConversationExchangeRecord.session_id == record.session_id)
        .order_by(ConversationExchangeRecord.position)
    ).all()
    session = {
        "session_id": record.session_id,
        "file_name": record.file_name,
        "title": record.title,
        "created_at": format_datetime(record.created_at),
        "updated_at": format_datetime(record.updated_at),
        "exchanges": [json_safe(exchange.payload) for exchange in exchanges],
    }
    return prepare_session(session)


def get_file_sessions(file_name):
    with database_session() as database:
        records = database.scalars(
            select(ConversationSessionRecord)
            .where(ConversationSessionRecord.file_name == file_name)
            .order_by(ConversationSessionRecord.updated_at.desc())
        ).all()
        return [
            _session_to_dict(database, record)
            for record in records
        ]


def get_session(session_id):
    with database_session() as database:
        record = database.get(ConversationSessionRecord, session_id)
        if record is None:
            return None
        return _session_to_dict(database, record)


def create_session(file_name):
    now = current_time()
    return {
        "session_id": str(uuid4()),
        "file_name": file_name,
        "title": "Session sans question",
        "created_at": now,
        "updated_at": now,
        "exchanges": [],
    }


def save_session(file_name, session):
    exchanges = session.get("exchanges", [])
    if not exchanges:
        return

    now = datetime.now()
    session_id = str(session.get("session_id") or uuid4())
    session["session_id"] = session_id
    session["file_name"] = file_name
    session["title"] = get_session_title(session)
    session["updated_at"] = format_datetime(now)

    with database_session() as database:
        record = database.get(ConversationSessionRecord, session_id)
        if record is None:
            record = ConversationSessionRecord(
                session_id=session_id,
                created_at=parse_datetime(session.get("created_at"), now),
            )
            database.add(record)

        record.file_name = file_name
        record.title = session["title"]
        record.updated_at = now

        database.execute(
            delete(ConversationExchangeRecord).where(
                ConversationExchangeRecord.session_id == session_id
            )
        )
        for position, exchange in enumerate(exchanges):
            database.add(
                ConversationExchangeRecord(
                    exchange_id=str(uuid4()),
                    session_id=session_id,
                    position=position,
                    payload=json_safe(exchange),
                )
            )


def get_alerts():
    with database_session() as database:
        records = database.scalars(
            select(AlertRuleRecord).order_by(AlertRuleRecord.updated_at.desc())
        ).all()
        return [json_safe(record.payload) for record in records]


def save_alert(alert):
    alert_id = str(alert.get("alert_id") or uuid4())
    alert_type = str(alert.get("type") or "")
    alert["alert_id"] = alert_id
    payload = json_safe(alert)

    with database_session() as database:
        previous = database.scalar(
            select(AlertRuleRecord).where(AlertRuleRecord.alert_type == alert_type)
        )
        if previous is not None:
            database.delete(previous)
            database.flush()
        database.add(
            AlertRuleRecord(
                alert_id=alert_id,
                alert_type=alert_type,
                payload=payload,
                updated_at=datetime.now(),
            )
        )


def delete_alert(alert_id):
    with database_session() as database:
        database.execute(
            delete(AlertRuleRecord).where(AlertRuleRecord.alert_id == alert_id)
        )


def get_annotations(file_name):
    with database_session() as database:
        records = database.scalars(
            select(AnnotationRecord)
            .where(AnnotationRecord.file_name == file_name)
            .order_by(AnnotationRecord.created_at.desc())
        ).all()
        return [json_safe(record.payload) for record in records]


def save_annotation(annotation):
    annotation["annotation_id"] = str(
        annotation.get("annotation_id") or uuid4()
    )
    annotation["created_at"] = annotation.get("created_at") or current_time()
    payload = json_safe(annotation)

    with database_session() as database:
        previous = database.get(
            AnnotationRecord,
            annotation["annotation_id"],
        )
        if previous is not None:
            database.delete(previous)
            database.flush()
        database.add(
            AnnotationRecord(
                annotation_id=annotation["annotation_id"],
                file_name=str(annotation.get("file_name") or ""),
                target_type=str(annotation.get("target_type") or "data_point"),
                target=json_safe(annotation.get("target") or {}),
                comment=str(annotation.get("comment") or ""),
                created_at=parse_datetime(annotation["created_at"]),
                payload=payload,
            )
        )
    return annotation


def delete_annotation(annotation_id):
    with database_session() as database:
        database.execute(
            delete(AnnotationRecord).where(
                AnnotationRecord.annotation_id == annotation_id
            )
        )
