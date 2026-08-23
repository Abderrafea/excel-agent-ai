import pandas as pd

from workbook_reader import read_structure


def test_reads_headers_from_each_sheet(tmp_path):
    path = tmp_path / "sales.xlsx"
    with pd.ExcelWriter(path) as workbook:
        pd.DataFrame({"Amount": [12.5]}).to_excel(workbook, sheet_name="Sales", index=False)
        pd.DataFrame({"Name": ["Alice"]}).to_excel(workbook, sheet_name="Customers", index=False)
    assert read_structure(path) == [
        {"name": "Sales", "columns": ["Amount"]},
        {"name": "Customers", "columns": ["Name"]},
    ]
