from hashlib import sha256
import json
from pathlib import Path

import pandas as pd
from openpyxl.utils.cell import get_column_letter

from workbook_reader import workbook_fingerprint


def revision(frame, path):
    fingerprint = frame.attrs["fingerprint"] or workbook_fingerprint(path)
    mapping = [frame.attrs["sheet"], frame.attrs["columns"], frame.attrs["joins"]]
    return sha256((fingerprint + json.dumps(mapping, sort_keys=True)).encode()).hexdigest()


def source_rows(frame, filters):
    rows = frame.dropna(subset=["Chiffre_Affaires"])
    for field in ("Client", "Produit"):
        if field in filters:
            values = rows[field].astype("string")
            target = filters[field]
            rows = rows.loc[values.isna() if target is None else values == target]
    if "month" in filters:
        rows = rows.loc[rows["Date"].dt.strftime("%Y-%m") == filters["month"]]
    if "start" in filters:
        rows = rows.loc[rows["Date"].dt.normalize() >= pd.Timestamp(filters["start"])]
    if "end" in filters:
        rows = rows.loc[rows["Date"].dt.normalize() <= pd.Timestamp(filters["end"])]
    if "known_client" in filters:
        rows = rows.dropna(subset=["Client"])
    return rows


def make_reference(frame, path, title, filters, version=None, amount=None):
    return {
        "file_name": Path(path).name, "revision": version or revision(frame, path),
        "title": title, "filters": filters, "amount": amount,
    }


def preview(frame, filters, offset, limit):
    rows = source_rows(frame, filters)
    page = rows.iloc[offset:offset + limit]
    headers = frame.attrs.get("headers", [])
    columns = frame.attrs["columns"]
    cells = {field: get_column_letter(headers.index(name) + 1) for field, name in columns.items() if name in headers}
    return {
        "sheet": frame.attrs["sheet"], "columns": columns, "column_letters": cells,
        "filters": filters, "formula": "Somme du chiffre d’affaires retenu",
        "total": round(float(rows["Chiffre_Affaires"].sum()), 2),
        "count": len(rows), "offset": offset, "limit": limit,
        "rows": [
            {
                "row": int(index), "amount": float(row["Chiffre_Affaires"]),
                "date": row["Date"].strftime("%Y-%m-%d") if pd.notna(row.get("Date")) else None,
                "client": str(row["Client"]) if pd.notna(row.get("Client")) else None,
                "product": str(row["Produit"]) if pd.notna(row.get("Produit")) else None,
            }
            for index, row in page.iterrows()
        ],
    }


def analysis_references(frame, path, tool, result):
    if isinstance(result, str) or not isinstance(path, (str, Path)) or not Path(path).is_file():
        return []
    filters = []
    if tool == "chiffre_affaires_total":
        filters = [("Chiffre d’affaires total", {}, result)]
    elif tool == "evolution_mensuelle":
        filters = [(item["mois"], {"month": item["mois"]}, item["chiffre_affaires"]) for item in result]
    elif tool == "meilleurs_clients":
        filters = [(str(item["client"]), {"Client": str(item["client"])}, item["chiffre_affaires"]) for item in result]
    elif tool == "ventes_par_periode":
        filters = [(f"{result['date_debut']} au {result['date_fin']}", {
            "start": result["date_debut"], "end": result["date_fin"],
        }, result["chiffre_affaires_total"])]
    elif tool == "comparaison_mois":
        filters = [(result[key], {"month": result[key]}, result[f"chiffre_affaires_{key}"]) for key in ("mois_1", "mois_2")]
    if not filters:
        return []
    version = revision(frame, path)
    return [make_reference(frame, path, label, query, version, amount) for label, query, amount in filters]


def prune_public_data(value):
    if isinstance(value, dict):
        return {key: prune_public_data(item) for key, item in value.items() if key != "sources"}
    if isinstance(value, list):
        return [prune_public_data(item) for item in value]
    return value
