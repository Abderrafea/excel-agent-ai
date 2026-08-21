from tools import ExcelTools


def evaluate_alerts(excel_file, rules):
    if not rules:
        return {"alerts": [], "error": None}

    monthly_sales = ExcelTools(excel_file).evolution_mensuelle()
    if isinstance(monthly_sales, str):
        return {"alerts": [], "error": monthly_sales}

    alerts = []
    for rule in rules:
        if rule.get("type") != "baisse_ca_mensuel":
            continue

        threshold = float(rule["seuil"])
        for previous, current in zip(monthly_sales, monthly_sales[1:]):
            previous_revenue = previous["chiffre_affaires"]
            current_revenue = current["chiffre_affaires"]
            if previous_revenue <= 0:
                continue

            decrease = (
                (previous_revenue - current_revenue)
                / previous_revenue
                * 100
            )
            if decrease >= threshold:
                alerts.append({
                    "type": rule["type"],
                    "seuil": threshold,
                    "mois_precedent": previous["mois"],
                    "mois_actuel": current["mois"],
                    "ca_precedent": previous_revenue,
                    "ca_actuel": current_revenue,
                    "baisse_pourcentage": round(decrease, 2),
                })

    return {"alerts": alerts, "error": None}
