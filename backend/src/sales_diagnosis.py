import re

from data_lineage import make_reference, revision
from data_quality import sales_warnings


def sales_months(frame):
    if not {"Date", "Chiffre_Affaires"} <= set(frame):
        raise ValueError("Associez les colonnes Date et Chiffre d’affaires.")
    return frame.dropna(subset=["Date", "Chiffre_Affaires"]).assign(
        month=lambda rows: rows["Date"].dt.strftime("%Y-%m"),
    )


def diagnose(frame, path, previous_month=None, current_month=None):
    rows = sales_months(frame).copy()
    months = sorted(rows["month"].unique())
    if len(months) < 2:
        raise ValueError("Le diagnostic nécessite deux mois de ventes exploitables.")
    for value in (previous_month, current_month):
        if value is not None and (not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", value) or value not in months):
            raise ValueError("Choisissez des mois présents dans le classeur au format AAAA-MM.")
    current_month = current_month or months[-1]
    if previous_month is None:
        previous_month = next((month for month in reversed(months) if month < current_month), None)
    if previous_month is None or previous_month >= current_month:
        raise ValueError("Le mois de référence doit précéder le mois analysé.")

    rows = rows.loc[rows["month"].isin([previous_month, current_month])].copy()
    rows["cents"] = (rows["Chiffre_Affaires"] * 100).round().astype("int64")
    previous = rows.loc[rows["month"] == previous_month]
    current = rows.loc[rows["month"] == current_month]
    previous_total = int(previous["cents"].sum())
    current_total = int(current["cents"].sum())
    change = current_total - previous_total
    frame_version = revision(frame, path)

    def period_sources(title, filters):
        return [
            make_reference(frame, path, f"{title} · {month}", {"month": month, **filters}, frame_version)
            for month in (previous_month, current_month)
        ]

    def contributions(field):
        if field not in rows:
            return []
        values = rows[field].astype("string")
        base = previous["cents"].groupby(values, dropna=False).agg(["sum", "size"])
        latest = current["cents"].groupby(values, dropna=False).agg(["sum", "size"])
        combined = base.merge(latest, how="outer", left_index=True, right_index=True, suffixes=("_base", "_latest")).fillna(0)
        output = []
        for value, item in combined.iterrows():
            label = str(value) if isinstance(value, str) else None
            before, after = int(item["sum_base"]), int(item["sum_latest"])
            output.append({
                "label": label, "previous": before / 100, "current": after / 100,
                "change": (after - before) / 100,
                "status": "new" if not item["size_base"] else "lost" if not item["size_latest"] else "active",
                "sources": period_sources(label or "Sans valeur", {field: label}),
            })
        return sorted(output, key=lambda item: (-abs(item["change"]), item["label"] or ""))

    return {
        "months": months, "previous_month": previous_month, "current_month": current_month,
        "previous": previous_total / 100, "current": current_total / 100,
        "change": change / 100, "percent": round(change / previous_total * 100, 2) if previous_total else None,
        "previous_transactions": len(previous), "current_transactions": len(current),
        "previous_basket": round(previous_total / 100 / len(previous), 2),
        "current_basket": round(current_total / 100 / len(current), 2),
        "clients": contributions("Client"), "products": contributions("Produit"),
        "warnings": sales_warnings(frame, ["Date", "Chiffre_Affaires"]),
        "sources": period_sources("Chiffre d’affaires", {}),
    }
