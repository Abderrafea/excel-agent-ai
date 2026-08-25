import pandas as pd

from data_quality import clean_sales, report_quality


def test_reports_bad_values_with_excel_rows_without_dropping_transactions():
    raw = pd.DataFrame(
        {"Date": ["2025-01-01", "oops", ""], "Chiffre_Affaires": [12.5, "invalid", 40]},
        index=[2, 3, 4],
    )
    raw.attrs.update(sheet="Ventes", columns={"Chiffre_Affaires": "Revenue"}, duplicate_rows=[], missing_links={})
    cleaned = clean_sales(raw)
    report = report_quality(raw, cleaned)
    assert cleaned["Chiffre_Affaires"].sum() == 52.5
    assert {(issue["code"], issue["field"]): issue["rows"] for issue in report["issues"]} == {
        ("missing", "Date"): [4], ("invalid", "Date"): [3], ("invalid", "Chiffre_Affaires"): [3],
    }
