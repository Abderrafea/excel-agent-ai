from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import delete, select

from database import (
    SharedReportRecord,
    database_session,
    format_datetime,
    json_safe,
    parse_datetime,
)


def current_datetime():
    return datetime.now()


def _record_to_report(record):
    report = json_safe(record.payload)
    report["active"] = record.active
    return report


def _add_report(database, report):
    report = json_safe(report)
    report_id = str(report.get("report_id") or uuid4())
    report["report_id"] = report_id
    created_at = parse_datetime(report.get("created_at"))
    expires_at = (
        parse_datetime(report.get("expires_at"))
        if report.get("expires_at")
        else None
    )
    database.add(
        SharedReportRecord(
            report_id=report_id,
            file_name=str(report.get("file_name") or ""),
            title=str(report.get("title") or "Rapport d'analyse Excel"),
            created_at=created_at,
            expires_at=expires_at,
            active=bool(report.get("active", False)),
            payload=report,
        )
    )


def load_shared_reports():
    with database_session() as database:
        records = database.scalars(
            select(SharedReportRecord).order_by(
                SharedReportRecord.created_at.desc()
            )
        ).all()
        return [_record_to_report(record) for record in records]


def save_shared_reports(reports):
    with database_session() as database:
        database.execute(delete(SharedReportRecord))
        for report in reports:
            _add_report(database, report)


def create_shared_report(
    file_name,
    title,
    exchanges=None,
    overview=None,
    annotations=None,
    comparison=None,
    simulation=None,
    alerts=None,
    risk_analysis=None,
    displayed_chart=None,
    validity_days=30,
):
    if not exchanges and not overview:
        raise ValueError("Le rapport doit contenir une analyse ou des echanges.")

    validity_days = int(validity_days)
    if validity_days < 1:
        raise ValueError("La duree de validite doit etre au moins de 1 jour.")

    created_at = current_datetime()
    report = {
        "report_id": str(uuid4()),
        "title": title or "Rapport d'analyse Excel",
        "file_name": file_name,
        "created_at": format_datetime(created_at, "T"),
        "expires_at": format_datetime(
            created_at + timedelta(days=validity_days),
            "T",
        ),
        "active": True,
        "overview": overview,
        "exchanges": exchanges or [],
        "annotations": annotations or [],
        "comparison": comparison,
        "simulation": simulation,
        "alerts": alerts,
        "risk_analysis": risk_analysis,
        "displayed_chart": displayed_chart,
    }
    report = json_safe(report)

    with database_session() as database:
        _add_report(database, report)
    return report


def report_is_available(report):
    if not report.get("active", False):
        return False

    expires_at = report.get("expires_at")
    if not expires_at:
        return True
    try:
        return current_datetime() < datetime.fromisoformat(expires_at)
    except ValueError:
        return False


def get_shared_report(report_id):
    with database_session() as database:
        record = database.get(SharedReportRecord, report_id)
        if record is None:
            return None
        report = _record_to_report(record)
        return report if report_is_available(report) else None


def list_shared_reports(file_name=None):
    with database_session() as database:
        query = select(SharedReportRecord)
        if file_name:
            query = query.where(SharedReportRecord.file_name == file_name)
        records = database.scalars(
            query.order_by(SharedReportRecord.created_at.desc())
        ).all()
        return [_record_to_report(record) for record in records]


def revoke_shared_report(report_id):
    with database_session() as database:
        record = database.get(SharedReportRecord, report_id)
        if record is None:
            return False
        report = _record_to_report(record)
        report["active"] = False
        record.active = False
        record.payload = json_safe(report)
        return True
