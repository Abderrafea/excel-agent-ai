from io import BytesIO

import pandas as pd
from fastapi.testclient import TestClient

import api.services
from api.main import app


def excel_content(revenue=1000):
    content = BytesIO()
    pd.DataFrame([
        {
            "Date": "2026-01-05",
            "Client": "Client A",
            "Produit": "Produit 1",
            "Quantite": 2,
            "Chiffre_Affaires": revenue,
        },
        {
            "Date": "2026-02-05",
            "Client": "Client A",
            "Produit": "Produit 1",
            "Quantite": 1,
            "Chiffre_Affaires": revenue / 2,
        },
    ]).to_excel(content, index=False)
    return content.getvalue()


def configure_imports(monkeypatch, tmp_path):
    import_dir = tmp_path / "imports"
    import_dir.mkdir()
    monkeypatch.setenv("EXCEL_IMPORT_DIR", str(import_dir))
    return import_dir


class FakeAgent:
    def __init__(self):
        self.http_client = None

    def ask_with_details(self, question, history=None):
        return {
            "question": question,
            "outil": "chiffre_affaires_total",
            "donnees_brutes": 1500,
            "reponse": f"Reponse de test avec {len(history or [])} echange(s).",
            "questions_suggerees": ["Montre-moi cela en camembert"],
            "graphique": None,
        }


def upload_excel(client, name="ventes.xlsx", revenue=1000):
    return client.post(
        "/api/v1/files",
        files={
            "files": (
                name,
                excel_content(revenue),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )


def test_health_and_openapi(isolated_database):
    with TestClient(app) as client:
        response = client.get("/api/v1/health")
        schema = client.get("/openapi.json")

    assert response.status_code == 200
    assert response.json()["database"] == "ok"
    assert schema.status_code == 200
    assert "/api/v1/questions" in schema.json()["paths"]


def test_excel_upload_list_and_duplicate(monkeypatch, tmp_path, isolated_database):
    configure_imports(monkeypatch, tmp_path)

    with TestClient(app) as client:
        first = upload_excel(client)
        duplicate = upload_excel(client, name="copie.xlsx")
        files = client.get("/api/v1/files")
        invalid = client.post(
            "/api/v1/files",
            files={"files": ("notes.txt", b"texte", "text/plain")},
        )

        overview = client.get(
            "/api/v1/analysis/overview",
            params={"file_name": "ventes.xlsx"},
        )
        removed = client.delete("/api/v1/files/ventes.xlsx")
        missing = client.get(
            "/api/v1/analysis/overview",
            params={"file_name": "ventes.xlsx"},
        )

    assert first.status_code == 200
    assert first.json()[0]["status"] == "saved"
    assert duplicate.json()[0]["status"] == "duplicate"
    assert len(files.json()) == 1
    assert invalid.json()[0]["status"] == "error"
    assert overview.status_code == 200
    assert overview.json()["result"]["total_revenue"] == 1500
    assert overview.json()["result"]["row_count"] == 2
    assert removed.status_code == 204
    assert missing.status_code == 404


def test_excel_upload_evaluates_alert_rules_automatically(
    monkeypatch,
    tmp_path,
    isolated_database,
):
    configure_imports(monkeypatch, tmp_path)

    with TestClient(app) as client:
        client.post(
            "/api/v1/alerts",
            json={"type": "baisse_ca_mensuel", "threshold": 10},
        )
        uploaded = upload_excel(client, "ventes_avec_baisse.xlsx", 1000)

    result = uploaded.json()[0]
    evaluation = result["alert_evaluation"]

    assert result["status"] == "saved"
    assert evaluation["file_name"] == "ventes_avec_baisse.xlsx"
    assert evaluation["error"] is None
    assert len(evaluation["alerts"]) == 1
    assert evaluation["alerts"][0]["baisse_pourcentage"] == 50


def test_contextual_question_creates_and_reuses_session(
    monkeypatch,
    tmp_path,
    isolated_database,
):
    configure_imports(monkeypatch, tmp_path)
    monkeypatch.setattr(
        api.services,
        "build_agent",
        lambda _excel_path, _risk_paths: FakeAgent(),
    )

    with TestClient(app) as client:
        upload_excel(client)
        first = client.post(
            "/api/v1/questions",
            json={
                "file_name": "ventes.xlsx",
                "question": "Quel est le chiffre d'affaires ?",
            },
        )
        session_id = first.json()["session_id"]
        second = client.post(
            "/api/v1/questions",
            json={
                "file_name": "ventes.xlsx",
                "session_id": session_id,
                "question": "Et pour la periode precedente ?",
            },
        )
        session = client.get(f"/api/v1/sessions/{session_id}")
        sessions = client.get("/api/v1/files/ventes.xlsx/sessions")

    assert first.status_code == 200
    assert second.status_code == 200
    assert "1 echange" in second.json()["exchange"]["reponse"]
    assert len(session.json()["exchanges"]) == 2
    assert len(sessions.json()) == 1


def test_analysis_alert_annotation_and_report_routes(
    monkeypatch,
    tmp_path,
    isolated_database,
):
    configure_imports(monkeypatch, tmp_path)
    monkeypatch.setattr(
        api.services,
        "build_agent",
        lambda _excel_path, _risk_paths: FakeAgent(),
    )

    with TestClient(app) as client:
        upload_excel(client, "periode_1.xlsx", 1000)
        upload_excel(client, "periode_2.xlsx", 1500)

        comparison = client.post(
            "/api/v1/analysis/comparison",
            json={
                "first_file_name": "periode_1.xlsx",
                "second_file_name": "periode_2.xlsx",
            },
        )
        simulation = client.post(
            "/api/v1/analysis/simulation",
            json={
                "file_name": "periode_1.xlsx",
                "price_change": 10,
                "quantity_change": -5,
            },
        )
        risk = client.post(
            "/api/v1/analysis/risks",
            json={
                "file_names": ["periode_1.xlsx", "periode_2.xlsx"],
                "minimum_score": 0,
                "limit": 10,
            },
        )
        alert = client.post(
            "/api/v1/alerts",
            json={"type": "baisse_ca_mensuel", "threshold": 10},
        )
        alert_evaluation = client.post(
            "/api/v1/alerts/evaluate",
            json={"file_name": "periode_1.xlsx"},
        )
        annotation = client.post(
            "/api/v1/annotations",
            json={
                "file_name": "periode_1.xlsx",
                "target_type": "chart",
                "target": {"chart_type": "ligne"},
                "comment": "Campagne marketing.",
            },
        )
        question = client.post(
            "/api/v1/questions",
            json={
                "file_name": "periode_1.xlsx",
                "question": "Quel est le chiffre d'affaires ?",
            },
        )
        report = client.post(
            "/api/v1/reports",
            json={
                "session_id": question.json()["session_id"],
                "validity_days": 7,
            },
        )
        report_id = report.json()["report_id"]
        shared = client.get(f"/api/v1/reports/{report_id}")
        file_report = client.post(
            "/api/v1/reports",
            json={
                "file_name": "periode_2.xlsx",
                "title": "Analyse de la deuxieme periode",
                "validity_days": 30,
            },
        )
        shared_file_report = client.get(
            f"/api/v1/reports/{file_report.json()['report_id']}"
        )

    assert comparison.status_code == 200
    assert comparison.json()["result"]["difference"] == 750
    assert simulation.status_code == 200
    assert simulation.json()["result"]["ca_projete"] == 1567.5
    assert risk.status_code == 200
    assert alert.status_code == 201
    assert alert_evaluation.status_code == 200
    assert annotation.status_code == 201
    assert report.status_code == 201
    assert shared.status_code == 200
    assert shared.json()["annotations"][0]["comment"] == "Campagne marketing."
    assert shared.json()["overview"]["total_revenue"] == 1500
    assert file_report.status_code == 201
    assert shared_file_report.status_code == 200
    assert shared_file_report.json()["overview"]["total_revenue"] == 2250
    assert shared_file_report.json()["exchanges"] == []
