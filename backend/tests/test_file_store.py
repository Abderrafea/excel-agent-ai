import sys
from io import BytesIO
from pathlib import Path

import pandas as pd


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from file_store import list_excel_files, save_uploaded_file


class UploadedFile:
    def __init__(self, name, content):
        self.name = name
        self.content = content

    def getvalue(self):
        return self.content


def create_excel(value):
    content = BytesIO()
    pd.DataFrame(
        [{"Date": "2026-01-01", "Chiffre_Affaires": value}]
    ).to_excel(content, index=False)
    return content.getvalue()


def test_duplicate_content_is_not_saved_twice(tmp_path):
    content = create_excel(100)
    first = save_uploaded_file(
        UploadedFile("premier.xlsx", content),
        tmp_path,
    )
    second = save_uploaded_file(
        UploadedFile("autre_nom.xlsx", content),
        tmp_path,
    )

    assert first["status"] == "saved"
    assert second["status"] == "duplicate"
    assert second["path"] == first["path"]
    assert len(list_excel_files(tmp_path)) == 1


def test_same_name_with_different_content_gets_unique_name(tmp_path):
    first = save_uploaded_file(
        UploadedFile("ventes.xlsx", create_excel(100)),
        tmp_path,
    )
    second = save_uploaded_file(
        UploadedFile("ventes.xlsx", create_excel(200)),
        tmp_path,
    )

    assert first["status"] == "saved"
    assert second["status"] == "saved"
    assert first["path"] != second["path"]
    assert len(list_excel_files(tmp_path)) == 2
