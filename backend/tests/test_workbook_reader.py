import pandas as pd
import pytest

from workbook_reader import load_sales, read_structure, suggest_mapping


def test_reads_headers_from_each_sheet(tmp_path):
    path = tmp_path / "sales.xlsx"
    with pd.ExcelWriter(path) as workbook:
        pd.DataFrame({"Amount": [12.5]}).to_excel(workbook, sheet_name="Sales", index=False)
        pd.DataFrame({"Name": ["Alice"]}).to_excel(workbook, sheet_name="Customers", index=False)
    assert read_structure(path) == [
        {"name": "Sales", "columns": ["Amount"]},
        {"name": "Customers", "columns": ["Name"]},
    ]


def test_suggests_and_joins_sales_without_multiplying_rows(tmp_path):
    path = tmp_path / "joined.xlsx"
    with pd.ExcelWriter(path) as workbook:
        pd.DataFrame({"ID_Client": [1], "Client": ["Alice"]}).to_excel(workbook, sheet_name="Clients", index=False)
        pd.DataFrame({"Customer_ID": [1, 2], "Revenue": [12.5, 90]}).to_excel(workbook, sheet_name="Sales", index=False)
    mapping = suggest_mapping(read_structure(path))
    result = load_sales(path, mapping)
    assert result.index.tolist() == [2, 3]
    assert result["Client"].tolist() == ["Alice", "2"]
    assert result["Chiffre_Affaires"].sum() == 102.5
    assert result.attrs["missing_links"] == {"Client": [3]}


def test_join_rejects_duplicate_dimension_keys(tmp_path):
    path = tmp_path / "duplicate.xlsx"
    with pd.ExcelWriter(path) as workbook:
        pd.DataFrame({"ID_Client": [1, 1], "Client": ["Alice", "Another name"]}).to_excel(
            workbook, sheet_name="Clients", index=False,
        )
        pd.DataFrame({"Customer_ID": [1], "Revenue": [12.5]}).to_excel(
            workbook, sheet_name="Sales", index=False,
        )
    with pytest.raises(ValueError, match="Clés en double"):
        load_sales(path, suggest_mapping(read_structure(path)))
