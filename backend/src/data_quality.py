import numpy as np
import pandas as pd


def missing(values):
    return values.isna() | values.astype("string").str.strip().eq("").fillna(False)


def clean_sales(data):
    sales = data.copy()
    if "Date" in sales:
        raw = sales["Date"]
        sales["Date"] = pd.to_datetime(
            raw.where(raw.map(lambda value: not isinstance(value, (int, float, np.number)))),
            format="mixed", errors="coerce",
        )
    for name in ("Chiffre_Affaires", "Quantite"):
        if name in sales:
            numeric = pd.to_numeric(sales[name], errors="coerce")
            sales[name] = numeric.where(np.isfinite(numeric))
            if name == "Chiffre_Affaires":
                sales[name] = sales[name].round(2)
    for name in ("Client", "Produit"):
        if name in sales:
            sales[name] = sales[name].astype("string").str.strip().mask(missing(sales[name]))
    return sales


def report_quality(raw, sales, offset=0, limit=100):
    issues = []

    def add(code, field, rows, severity, impact):
        rows = list(rows)
        if rows:
            issues.append({
                "code": code, "field": field, "count": len(rows),
                "rows": [int(row) for row in rows[offset:offset + limit]],
                "severity": severity, "impact": impact,
                "column": raw.attrs["columns"].get(field, field),
            })

    for field in ("Date", "Chiffre_Affaires", "Client", "Produit", "Quantite"):
        impact = f"Ligne écartée des analyses qui utilisent {field}."
        if field in raw:
            absent = missing(raw[field])
            add("missing", field, raw.index[absent], "warning", impact)
            if field in ("Date", "Chiffre_Affaires", "Quantite"):
                add("invalid", field, raw.index[~absent & sales[field].isna()], "error", impact)

    add("duplicate", None, raw.attrs["duplicate_rows"], "warning", "Lignes conservées dans les analyses.")
    for field, rows in raw.attrs["missing_links"].items():
        add("unmatched", field, rows, "warning", "Les identifiants sans correspondance restent visibles.")
    if "Chiffre_Affaires" in sales:
        amounts = sales["Chiffre_Affaires"].dropna()
        if len(amounts) >= 4:
            first, third = amounts.quantile([.25, .75])
            margin = 1.5 * (third - first)
            unusual = amounts[(amounts < first - margin) | (amounts > third + margin)]
            add("outlier", "Chiffre_Affaires", unusual.index, "info", "Montants conservés dans les analyses.")
    return {
        "sheet": raw.attrs["sheet"], "row_count": len(raw), "issues": issues, "offset": offset, "limit": limit,
        "missing_columns": [name for name in ("Date", "Chiffre_Affaires") if name not in sales],
    }


def sales_warnings(frame, fields):
    return [
        f"{count} ligne(s) sans valeur valide pour {column}."
        for column in fields if column in frame
        if (count := int(frame[column].isna().sum()))
    ]
