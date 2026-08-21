import sys
from io import BytesIO
from pathlib import Path

import pandas as pd
import database


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from alerts import evaluate_alerts
from agent import TOOL_DEFINITIONS
from tools import ExcelTools


def create_alert_file():
    excel_file = BytesIO()
    pd.DataFrame([
        {"Date": "2026-01-05", "Chiffre_Affaires": 10000},
        {"Date": "2026-02-05", "Chiffre_Affaires": 8000},
        {"Date": "2026-03-05", "Chiffre_Affaires": 8500},
    ]).to_excel(excel_file, index=False)
    excel_file.seek(0)
    return excel_file


def test_monthly_revenue_decrease_triggers_alert():
    result = evaluate_alerts(
        create_alert_file(),
        [{"type": "baisse_ca_mensuel", "seuil": 10}],
    )

    assert result["error"] is None
    assert len(result["alerts"]) == 1
    assert result["alerts"][0]["mois_precedent"] == "2026-01"
    assert result["alerts"][0]["mois_actuel"] == "2026-02"
    assert result["alerts"][0]["baisse_pourcentage"] == 20


def test_no_alert_when_decrease_is_below_threshold():
    result = evaluate_alerts(
        create_alert_file(),
        [{"type": "baisse_ca_mensuel", "seuil": 25}],
    )

    assert result["alerts"] == []


def test_alert_tools_are_exposed_to_the_llm():
    tool_names = {item["function"]["name"] for item in TOOL_DEFINITIONS}

    assert {
        "create_alert",
        "get_alerts",
        "delete_alert",
        "evaluate_alerts",
    } <= tool_names


def test_alert_tools_persist_and_evaluate_between_sessions(
    isolated_database,
    tmp_path,
):
    excel_path = tmp_path / "ventes_alertes.xlsx"
    pd.DataFrame([
        {"Date": "2026-01-05", "Chiffre_Affaires": 10000},
        {"Date": "2026-02-05", "Chiffre_Affaires": 8000},
        {"Date": "2026-03-05", "Chiffre_Affaires": 8500},
    ]).to_excel(excel_path, index=False)

    first_session_tools = ExcelTools(excel_path)
    created = first_session_tools.get_tool(
        "create_alert",
        {"threshold": 10},
    )

    assert created["status"] == "created"
    assert created["alert"]["seuil"] == 10

    database.reset_database_state()
    second_session_tools = ExcelTools(excel_path)
    stored = second_session_tools.get_tool("get_alerts")
    evaluation = second_session_tools.get_tool("evaluate_alerts")

    assert stored["count"] == 1
    assert evaluation["rules_evaluated"] == 1
    assert len(evaluation["alerts"]) == 1
    assert evaluation["alerts"][0]["baisse_pourcentage"] == 20

    deleted = second_session_tools.get_tool(
        "delete_alert",
        {"alert_type": "baisse_ca_mensuel"},
    )

    assert deleted["status"] == "deleted"
    assert second_session_tools.get_tool("get_alerts")["count"] == 0
