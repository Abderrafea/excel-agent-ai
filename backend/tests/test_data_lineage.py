import pandas as pd

from data_lineage import preview, prune_public_data


def test_previews_only_valid_rows_and_keeps_cents():
    frame = pd.DataFrame({
        "Date": pd.to_datetime(["2025-03-01", "2025-03-02", "2025-04-01"]),
        "Chiffre_Affaires": [12.43, 22.56, 90],
    }, index=[2, 3, 4])
    frame.attrs.update(sheet="Ventes", columns={"Chiffre_Affaires": "Revenue"})
    source = preview(frame, {"month": "2025-03"}, 1, 1)
    assert source["count"] == 2
    assert source["total"] == 34.99
    assert source["rows"][0]["row"] == 3
    assert prune_public_data({"exchange": {"sources": ["private"], "value": 4}}) == {"exchange": {"value": 4}}
