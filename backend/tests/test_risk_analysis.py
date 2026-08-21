import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from risk_analysis import analyze_client_risk, combine_risk_sources, filter_risk_result


def create_risk_data():
    return pd.DataFrame([
        {"Date": "2026-01-05", "Client": "Client A", "Chiffre_Affaires": 600, "Quantite": 6},
        {"Date": "2026-01-20", "Client": "Client A", "Chiffre_Affaires": 400, "Quantite": 4},
        {"Date": "2026-02-01", "Client": "Client A", "Chiffre_Affaires": 200, "Quantite": 2},
        {"Date": "2026-01-10", "Client": "Client B", "Chiffre_Affaires": 500, "Quantite": 5},
        {"Date": "2026-02-28", "Client": "Client B", "Chiffre_Affaires": 500, "Quantite": 5},
        {"Date": "2026-01-15", "Client": "Client C", "Chiffre_Affaires": 800, "Quantite": 8},
        {"Date": "2026-02-12", "Client": "Client D", "Chiffre_Affaires": 300, "Quantite": 3},
    ])


def test_risk_analysis_segments_clients_and_explains_reasons():
    result = analyze_client_risk([create_risk_data()])
    clients = {item["client"]: item for item in result["clients"]}

    assert result["periode_precedente"] == "2026-01"
    assert result["periode_recente"] == "2026-02"
    assert clients["Client A"]["niveau_risque"] == "eleve"
    assert clients["Client A"]["baisse_ca_pourcentage"] == 80
    assert clients["Client B"]["niveau_risque"] == "faible"
    assert clients["Client C"]["niveau_risque"] == "eleve"
    assert clients["Client D"]["niveau_risque"] == "nouveau"
    assert clients["Client D"]["score_risque"] == 0


def test_multiple_sources_are_combined_without_duplicate_rows():
    dataframe = create_risk_data()
    combined = combine_risk_sources([dataframe, dataframe.copy()])

    assert len(combined) == len(dataframe)


def test_filter_keeps_only_clients_above_the_threshold():
    result = analyze_client_risk([create_risk_data()])
    filtered = filter_risk_result(result, minimum_score=60, limit=5)

    assert filtered["clients_retournes"] == 2
    assert all(client["score_risque"] >= 60 for client in filtered["clients"])


def test_single_period_is_rejected():
    dataframe = create_risk_data()
    dataframe = dataframe[pd.to_datetime(dataframe["Date"]).dt.month == 1]

    with pytest.raises(ValueError, match="deux mois"):
        analyze_client_risk([dataframe])


def test_missing_required_columns_are_rejected():
    with pytest.raises(ValueError, match="Chiffre_Affaires"):
        analyze_client_risk([
            pd.DataFrame([{"Date": datetime(2026, 1, 1), "Client": "A"}])
        ])
