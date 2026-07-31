import sys
from io import BytesIO
from pathlib import Path

import pandas as pd


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reporting import build_report_html


def create_report_file():
    excel_file = BytesIO()
    dataframe = pd.DataFrame(
        [
            {
                "Date": "2026-01-05",
                "Client": "Client A",
                "Produit": "Ordinateur",
                "Quantite": 2,
                "Chiffre_Affaires": 10000,
            },
            {
                "Date": "2026-02-05",
                "Client": "Client B",
                "Produit": "Souris",
                "Quantite": 5,
                "Chiffre_Affaires": 1000,
            },
        ]
    )
    dataframe.to_excel(excel_file, index=False)
    excel_file.seek(0)
    return excel_file


def test_build_report_html():
    report = build_report_html(create_report_file())

    assert "Rapport des ventes" in report
    assert "11 000.00 DH" in report
    assert "Client A" in report
    assert "2026-01" in report
