import sys
from io import BytesIO
from pathlib import Path

import pandas as pd


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from alerts import evaluate_alerts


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
