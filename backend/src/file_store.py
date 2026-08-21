import hashlib
import re
from io import BytesIO
from pathlib import Path

import pandas as pd


IMPORT_DIR = Path(__file__).resolve().parent.parent / "imports"
ALLOWED_EXTENSIONS = {".xlsx", ".xls"}


def sanitize_file_name(file_name):
    original = Path(file_name).name
    suffix = Path(original).suffix.lower()
    stem = Path(original).stem
    clean_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._")
    return f"{clean_stem or 'fichier_excel'}{suffix}"


def file_hash(content):
    return hashlib.sha256(content).hexdigest()


def validate_excel(content):
    try:
        pd.ExcelFile(BytesIO(content))
    except Exception as error:
        raise ValueError(f"Fichier Excel invalide ou illisible : {error}") from error


def list_excel_files(storage_dir=IMPORT_DIR):
    directory = Path(storage_dir)
    if not directory.exists():
        return []

    files = [
        path
        for path in directory.iterdir()
        if path.is_file() and path.suffix.lower() in ALLOWED_EXTENSIONS
    ]
    return sorted(
        files,
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )


def find_duplicate(content, storage_dir=IMPORT_DIR):
    expected_hash = file_hash(content)
    for stored_file in list_excel_files(storage_dir):
        if file_hash(stored_file.read_bytes()) == expected_hash:
            return stored_file
    return None


def unique_destination(file_name, content, storage_dir=IMPORT_DIR):
    directory = Path(storage_dir)
    destination = directory / sanitize_file_name(file_name)
    if not destination.exists():
        return destination

    suffix = destination.suffix
    return directory / f"{destination.stem}_{file_hash(content)[:8]}{suffix}"


def save_uploaded_file(uploaded_file, storage_dir=IMPORT_DIR):
    return save_excel_content(
        uploaded_file.name,
        uploaded_file.getvalue(),
        storage_dir,
    )


def save_excel_content(file_name, content, storage_dir=IMPORT_DIR):
    extension = Path(file_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Seuls les fichiers .xlsx et .xls sont acceptes.")

    validate_excel(content)

    duplicate = find_duplicate(content, storage_dir)
    if duplicate:
        return {
            "status": "duplicate",
            "path": duplicate,
            "original_name": file_name,
        }

    directory = Path(storage_dir)
    directory.mkdir(parents=True, exist_ok=True)
    destination = unique_destination(file_name, content, directory)
    destination.write_bytes(content)
    return {
        "status": "saved",
        "path": destination,
        "original_name": file_name,
    }


def save_uploaded_files(uploaded_files, storage_dir=IMPORT_DIR):
    results = []
    for uploaded_file in uploaded_files or []:
        try:
            results.append(save_uploaded_file(uploaded_file, storage_dir))
        except Exception as error:
            results.append({
                "status": "error",
                "original_name": uploaded_file.name,
                "error": str(error),
            })
    return results
