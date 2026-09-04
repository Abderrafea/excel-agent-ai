from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock

import pandas as pd
from fastapi.testclient import TestClient

from agent import ExcelAgent, TOOL_DEFINITIONS
from api.main import app
from api.routers import files
from tools import ExcelTools


def demo_workbook():
    content = BytesIO()
    with pd.ExcelWriter(content) as workbook:
        pd.DataFrame({"ID_Client": [1], "Client": ["Alice"]}).to_excel(workbook, sheet_name="Clients", index=False)
        dates = list(pd.date_range("2024-01-01", periods=24, freq="MS"))
        pd.DataFrame({
            "Date vente": dates + ["invalide"],
            "Customer_ID": [1] * 23 + [2, 1],
            "Revenue": [100.25] * 23 + [75.12, "invalide"],
        }).to_excel(workbook, sheet_name="Ventes", index=False)
    return content.getvalue()


def test_import_quality_diagnosis_sources_and_forecast(monkeypatch, tmp_path, isolated_database):
    monkeypatch.setenv("EXCEL_IMPORT_DIR", str(tmp_path / "imports"))
    base = "/api/v1/files/demo.xlsx"
    with TestClient(app) as client:
        upload = client.post("/api/v1/files", files={"files": ("demo.xlsx", demo_workbook())})
        assert upload.json()[0]["status"] == "saved"
        structure = client.get(f"{base}/structure").json()
        mapping = structure["mapping"]
        monkeypatch.setattr(files, "suggest_mapping_with_ai", lambda sheets: structure["mapping"])
        suggestion = client.post(f"{base}/suggest-mapping")
        assert suggestion.json()["mapping"] == mapping
        assert mapping["sheet"] == "Ventes"
        assert mapping["joins"]["Client"]["lookup_key"] == "ID_Client"
        assert client.put(f"{base}/mapping", json=mapping).status_code == 200
        assert client.get(f"{base}/structure").json()["confirmed"]

        quality = client.get(f"{base}/quality").json()
        assert any(issue["code"] == "unmatched" and issue["rows"] == [25] for issue in quality["issues"])
        assert any(issue["field"] == "Date" and issue["rows"] == [26] for issue in quality["issues"])

        request = {"file_name": "demo.xlsx"}
        result = client.post("/api/v1/analysis/diagnosis", json=request).json()["result"]
        assert result["change"] == -25.13
        assert {item["label"] for item in result["clients"]} == {"Alice", "2"}
        source = result["sources"][1]
        detail = client.post("/api/v1/analysis/sources", json=source).json()
        assert detail["total"] == 75.12
        assert detail["column_letters"]["Chiffre_Affaires"] == "C"
        assert detail["rows"][0]["row"] == 25
        assert client.post("/api/v1/analysis/sources", json={**source, "revision": "0" * 64}).status_code == 409
        mapping["joins"] = {}
        assert client.put(f"{base}/mapping", json=mapping).status_code == 200
        assert client.post("/api/v1/analysis/sources", json=source).status_code == 409

        forecast = client.post("/api/v1/analysis/forecast", json=request).json()["result"]
        assert len(forecast["forecast"]) == 3
        assert forecast["forecast"][0]["month"] == "2026-01"
        assert set(forecast["metrics"]) == {"naive", "holt_winters"}


def test_groq_tools_use_local_workbook(tmp_path):
    path = tmp_path / "demo.xlsx"
    path.write_bytes(demo_workbook())
    tools = ExcelTools(path)
    expected = {
        "analyser_qualite_donnees": "issues",
        "diagnostiquer_variation_ca": "change",
        "prevoir_ventes": "forecast",
    }
    assert expected.keys() <= {item["function"]["name"] for item in TOOL_DEFINITIONS}
    for tool, field in expected.items():
        call = Mock(id="tool-call", function=SimpleNamespace(name=tool, arguments="{}"))
        call.model_dump.return_value = {
            "id": "tool-call", "type": "function", "function": {"name": tool, "arguments": "{}"},
        }
        messages = [
            SimpleNamespace(content=None, tool_calls=[call]),
            SimpleNamespace(content='{"reponse":"Analyse calculée.","questions_suggerees":[]}', tool_calls=[]),
        ]
        completion = Mock(side_effect=[
            SimpleNamespace(choices=[SimpleNamespace(message=message)]) for message in messages
        ])
        agent = ExcelAgent.__new__(ExcelAgent)
        agent.model = "test"
        agent.tools = tools
        agent.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=completion)))
        result = agent.ask_with_details("Analyse les ventes.")
        assert result["outil"] == tool
        assert field in result["donnees_brutes"]
        if tool == "diagnostiquer_variation_ca":
            assert len(result["sources"]) == 2
