import sys
from datetime import datetime
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import shared_reports


def configure_storage(monkeypatch, tmp_path):
    monkeypatch.setattr(shared_reports, "MEMORY_DIR", tmp_path)
    monkeypatch.setattr(
        shared_reports,
        "SHARED_REPORTS_FILE",
        tmp_path / "shared_reports.json",
    )
    monkeypatch.setattr(
        shared_reports,
        "current_datetime",
        lambda: datetime(2026, 8, 7, 10, 0, 0),
    )


def create_test_report():
    return shared_reports.create_shared_report(
        file_name="ventes.xlsx",
        title="Analyse des ventes",
        exchanges=[{
            "question": "Quel est le chiffre d'affaires total ?",
            "reponse": "Le chiffre d'affaires total est de 17 500 DH.",
            "outil": "chiffre_affaires_total",
            "donnees_brutes": 17500,
        }],
        annotations=[{"comment": "Resultat valide."}],
        risk_analysis={"exchange": {"reponse": "Client A est a risque."}},
        validity_days=7,
    )


def test_shared_report_is_saved_as_a_snapshot(monkeypatch, tmp_path):
    configure_storage(monkeypatch, tmp_path)

    report = create_test_report()
    loaded = shared_reports.get_shared_report(report["report_id"])

    assert loaded == report
    assert loaded["file_name"] == "ventes.xlsx"
    assert loaded["expires_at"] == "2026-08-14T10:00:00"
    assert loaded["risk_analysis"]["exchange"]["reponse"] == "Client A est a risque."
    assert "excel_file" not in loaded


def test_shared_report_can_be_revoked(monkeypatch, tmp_path):
    configure_storage(monkeypatch, tmp_path)
    report = create_test_report()

    assert shared_reports.revoke_shared_report(report["report_id"])
    assert shared_reports.get_shared_report(report["report_id"]) is None
    assert not shared_reports.list_shared_reports()[0]["active"]


def test_expired_shared_report_is_unavailable(monkeypatch, tmp_path):
    configure_storage(monkeypatch, tmp_path)
    report = create_test_report()
    monkeypatch.setattr(
        shared_reports,
        "current_datetime",
        lambda: datetime(2026, 8, 15, 10, 0, 0),
    )

    assert shared_reports.get_shared_report(report["report_id"]) is None
