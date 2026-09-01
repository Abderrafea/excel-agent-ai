import pandas as pd

from sales_diagnosis import diagnose


def test_contributions_account_for_the_entire_change(tmp_path):
    path = tmp_path / "test.xlsx"
    path.touch()
    frame = pd.DataFrame({
        "Date": pd.to_datetime(["2025-02-01", "2025-02-02", "2025-03-01", "2025-03-02"]),
        "Chiffre_Affaires": [40.35, 20, 10.25, 30],
        "Client": ["A", "B", "A", None],
        "Produit": ["P", "Q", "P", "Q"],
    })
    frame.attrs.update(sheet="Ventes", columns={}, joins={}, fingerprint=None)
    result = diagnose(frame, path, current_month="2025-03")
    assert result["change"] == -20.10
    assert round(sum(item["change"] for item in result["clients"]), 2) == result["change"]
    assert round(sum(item["change"] for item in result["products"]), 2) == result["change"]
    assert next(item for item in result["clients"] if item["label"] == "B")["status"] == "lost"
