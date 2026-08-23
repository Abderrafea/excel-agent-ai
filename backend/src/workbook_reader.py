import pandas as pd


def read_structure(source):
    """Inspect headers without loading transaction rows."""
    with pd.ExcelFile(source) as workbook:
        return [
            {
                "name": name,
                "columns": [
                    str(column)
                    for column in workbook.parse(name, nrows=0).columns
                ],
            }
            for name in workbook.sheet_names
        ]
