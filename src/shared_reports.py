import json
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4


MEMORY_DIR = Path(__file__).resolve().parent.parent / "memory"
SHARED_REPORTS_FILE = MEMORY_DIR / "shared_reports.json"


def current_datetime():
    return datetime.now()


def load_shared_reports():
    if not SHARED_REPORTS_FILE.exists():
        return []

    try:
        with SHARED_REPORTS_FILE.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except (json.JSONDecodeError, OSError):
        return []

    return data if isinstance(data, list) else []


def save_shared_reports(reports):
    MEMORY_DIR.mkdir(exist_ok=True)
    with SHARED_REPORTS_FILE.open("w", encoding="utf-8") as file:
        json.dump(reports, file, ensure_ascii=False, indent=2, default=str)


def create_shared_report(
    file_name,
    title,
    exchanges,
    annotations=None,
    comparison=None,
    simulation=None,
    alerts=None,
    risk_analysis=None,
    displayed_chart=None,
    validity_days=30,
):
    if not exchanges:
        raise ValueError("Une session sans echange ne peut pas etre partagee.")

    validity_days = int(validity_days)
    if validity_days < 1:
        raise ValueError("La duree de validite doit etre au moins de 1 jour.")

    created_at = current_datetime()
    report = {
        "report_id": str(uuid4()),
        "title": title or "Rapport d'analyse Excel",
        "file_name": file_name,
        "created_at": created_at.isoformat(timespec="seconds"),
        "expires_at": (
            created_at + timedelta(days=validity_days)
        ).isoformat(timespec="seconds"),
        "active": True,
        "exchanges": exchanges,
        "annotations": annotations or [],
        "comparison": comparison,
        "simulation": simulation,
        "alerts": alerts,
        "risk_analysis": risk_analysis,
        "displayed_chart": displayed_chart,
    }

    report = json.loads(json.dumps(report, ensure_ascii=False, default=str))
    reports = load_shared_reports()
    reports.insert(0, report)
    save_shared_reports(reports)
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
    for report in load_shared_reports():
        if report.get("report_id") == report_id:
            return report if report_is_available(report) else None
    return None


def list_shared_reports(file_name=None):
    reports = load_shared_reports()
    if file_name:
        reports = [
            report
            for report in reports
            if report.get("file_name") == file_name
        ]
    return sorted(
        reports,
        key=lambda report: report.get("created_at", ""),
        reverse=True,
    )


def revoke_shared_report(report_id):
    reports = load_shared_reports()
    revoked = False

    for report in reports:
        if report.get("report_id") == report_id:
            report["active"] = False
            revoked = True
            break

    if revoked:
        save_shared_reports(reports)
    return revoked
