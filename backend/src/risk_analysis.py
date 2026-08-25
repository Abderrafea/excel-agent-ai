import unicodedata
import re

import pandas as pd

from workbook_reader import read_sales


REQUIRED_COLUMNS = ["Client", "Date", "Chiffre_Affaires"]


def normalize_column_name(value):
    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(character for character in text if not unicodedata.combining(character))
    return re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()


def canonical_columns(dataframe):
    aliases = {
        "client": "Client",
        "customer": "Client",
        "date": "Date",
        "date_vente": "Date",
        "chiffre_affaires": "Chiffre_Affaires",
        "chiffre_d_affaires": "Chiffre_Affaires",
        "ca": "Chiffre_Affaires",
        "montant": "Chiffre_Affaires",
        "quantite": "Quantite",
        "quantity": "Quantite",
    }
    renamed = {}
    available = set(dataframe.columns)
    for column in dataframe.columns:
        normalized = normalize_column_name(column)
        if normalized in aliases and aliases[normalized] not in available:
            renamed[column] = aliases[normalized]
            available.add(aliases[normalized])

    return dataframe.rename(columns=renamed)


def read_risk_source(source):
    if isinstance(source, pd.DataFrame):
        dataframe = source.copy()
    else:
        if hasattr(source, "seek"):
            source.seek(0)
        dataframe = read_sales(source)

    dataframe = canonical_columns(dataframe)
    missing_columns = [
        column for column in REQUIRED_COLUMNS if column not in dataframe.columns
    ]
    if missing_columns:
        raise ValueError(
            "Colonnes obligatoires manquantes : "
            + ", ".join(missing_columns)
            + "."
        )

    selected_columns = REQUIRED_COLUMNS.copy()
    if "Quantite" in dataframe.columns:
        selected_columns.append("Quantite")

    dataframe = dataframe[selected_columns].copy()
    dataframe["Date"] = pd.to_datetime(dataframe["Date"], errors="coerce")
    dataframe["Chiffre_Affaires"] = pd.to_numeric(
        dataframe["Chiffre_Affaires"],
        errors="coerce",
    )
    if "Quantite" in dataframe.columns:
        dataframe["Quantite"] = pd.to_numeric(
            dataframe["Quantite"],
            errors="coerce",
        ).fillna(0)

    dataframe = dataframe.dropna(
        subset=["Client", "Date", "Chiffre_Affaires"]
    )
    dataframe["Client"] = dataframe["Client"].astype(str).str.strip()
    dataframe = dataframe[dataframe["Client"] != ""]
    return dataframe


def combine_risk_sources(sources):
    sources = list(sources or [])
    if not sources:
        raise ValueError("Aucun fichier selectionne pour l'analyse des risques.")

    dataframes = [read_risk_source(source) for source in sources]
    combined = pd.concat(dataframes, ignore_index=True, sort=False)
    combined = combined.drop_duplicates().sort_values("Date")
    if combined.empty:
        raise ValueError("Les fichiers selectionnes ne contiennent aucune vente valide.")
    return combined


def decrease_percentage(previous_value, current_value):
    if previous_value <= 0:
        return 0.0
    decrease = (previous_value - current_value) / previous_value * 100
    return round(max(0.0, decrease), 2)


def inactivity_score(days):
    if days >= 60:
        return 40
    if days >= 30:
        return 25
    if days >= 15:
        return 10
    return 0


def revenue_score(decrease):
    if decrease >= 75:
        return 30
    if decrease >= 50:
        return 25
    if decrease >= 25:
        return 15
    if decrease >= 10:
        return 5
    return 0


def orders_score(decrease):
    if decrease >= 75:
        return 20
    if decrease >= 50:
        return 15
    if decrease >= 25:
        return 10
    if decrease >= 10:
        return 5
    return 0


def average_basket_score(decrease):
    if decrease >= 50:
        return 10
    if decrease >= 25:
        return 7
    if decrease >= 10:
        return 3
    return 0


def risk_level(score):
    if score >= 60:
        return "eleve"
    if score >= 30:
        return "moyen"
    return "faible"


def build_reasons(
    current_orders,
    revenue_decrease,
    orders_decrease,
    quantity_decrease,
    basket_decrease,
    inactive_days,
):
    reasons = []
    if current_orders == 0:
        reasons.append("aucun achat pendant la periode recente")
    if revenue_decrease >= 10:
        reasons.append(
            f"baisse du chiffre d'affaires de {revenue_decrease:.2f} %"
        )
    if orders_decrease >= 10:
        reasons.append(
            f"baisse du nombre de commandes de {orders_decrease:.2f} %"
        )
    if quantity_decrease is not None and quantity_decrease >= 10:
        reasons.append(
            f"baisse de la quantite achetee de {quantity_decrease:.2f} %"
        )
    if basket_decrease >= 10:
        reasons.append(
            f"baisse du panier moyen de {basket_decrease:.2f} %"
        )
    if inactive_days >= 15:
        reasons.append(f"aucun achat depuis {inactive_days} jours")
    if not reasons:
        reasons.append("activite stable sur les deux periodes")
    return reasons


def analyze_client_risk(sources):
    sources = list(sources or [])
    dataframe = combine_risk_sources(sources)
    dataframe["Mois"] = dataframe["Date"].dt.to_period("M").astype(str)
    periods = sorted(dataframe["Mois"].unique())
    if len(periods) < 2:
        raise ValueError(
            "Au moins deux mois de donnees sont necessaires pour mesurer une evolution."
        )

    previous_period, current_period = periods[-2], periods[-1]
    previous_data = dataframe[dataframe["Mois"] == previous_period]
    current_data = dataframe[dataframe["Mois"] == current_period]
    reference_date = dataframe["Date"].max()
    clients = sorted(
        set(previous_data["Client"]) | set(current_data["Client"])
    )

    results = []
    for client in clients:
        previous_client = previous_data[previous_data["Client"] == client]
        current_client = current_data[current_data["Client"] == client]
        all_client = dataframe[dataframe["Client"] == client]

        previous_revenue = float(previous_client["Chiffre_Affaires"].sum())
        current_revenue = float(current_client["Chiffre_Affaires"].sum())
        previous_orders = int(len(previous_client))
        current_orders = int(len(current_client))
        previous_basket = (
            previous_revenue / previous_orders if previous_orders else 0.0
        )
        current_basket = current_revenue / current_orders if current_orders else 0.0
        last_purchase = all_client["Date"].max()
        inactive_days = int((reference_date - last_purchase).days)

        revenue_decrease = decrease_percentage(
            previous_revenue,
            current_revenue,
        )
        orders_decrease = decrease_percentage(
            previous_orders,
            current_orders,
        )
        basket_decrease = decrease_percentage(
            previous_basket,
            current_basket,
        )

        quantity_decrease = None
        previous_quantity = None
        current_quantity = None
        if "Quantite" in dataframe.columns:
            previous_quantity = float(previous_client["Quantite"].sum())
            current_quantity = float(current_client["Quantite"].sum())
            quantity_decrease = decrease_percentage(
                previous_quantity,
                current_quantity,
            )

        is_new_client = previous_orders == 0 and current_orders > 0
        if is_new_client:
            score = 0
            level = "nouveau"
            reasons = ["nouveau client pendant la periode recente"]
        else:
            score = min(
                100,
                inactivity_score(inactive_days)
                + revenue_score(revenue_decrease)
                + orders_score(orders_decrease)
                + average_basket_score(basket_decrease),
            )
            level = risk_level(score)
            reasons = build_reasons(
                current_orders,
                revenue_decrease,
                orders_decrease,
                quantity_decrease,
                basket_decrease,
                inactive_days,
            )

        results.append({
            "client": client,
            "score_risque": int(score),
            "niveau_risque": level,
            "ca_periode_precedente": round(previous_revenue, 2),
            "ca_periode_recente": round(current_revenue, 2),
            "baisse_ca_pourcentage": revenue_decrease,
            "commandes_periode_precedente": previous_orders,
            "commandes_periode_recente": current_orders,
            "baisse_commandes_pourcentage": orders_decrease,
            "quantite_periode_precedente": previous_quantity,
            "quantite_periode_recente": current_quantity,
            "baisse_quantite_pourcentage": quantity_decrease,
            "panier_moyen_precedent": round(previous_basket, 2),
            "panier_moyen_recent": round(current_basket, 2),
            "baisse_panier_pourcentage": basket_decrease,
            "dernier_achat": last_purchase.strftime("%Y-%m-%d"),
            "jours_sans_achat": inactive_days,
            "raisons": reasons,
        })

    results.sort(
        key=lambda item: (item["score_risque"], item["client"]),
        reverse=True,
    )
    summary = {
        "eleve": sum(item["niveau_risque"] == "eleve" for item in results),
        "moyen": sum(item["niveau_risque"] == "moyen" for item in results),
        "faible": sum(item["niveau_risque"] == "faible" for item in results),
        "nouveau": sum(item["niveau_risque"] == "nouveau" for item in results),
    }
    return {
        "periode_precedente": previous_period,
        "periode_recente": current_period,
        "date_reference": reference_date.strftime("%Y-%m-%d"),
        "nombre_fichiers": len(sources),
        "nombre_clients": len(results),
        "resume": summary,
        "clients": results,
    }


def filter_risk_result(result, minimum_score=30, limit=10):
    minimum_score = max(0, min(100, int(minimum_score)))
    limit = max(1, min(100, int(limit)))
    filtered_clients = [
        client
        for client in result["clients"]
        if client["score_risque"] >= minimum_score
    ][:limit]
    filtered_result = dict(result)
    filtered_result["seuil_score"] = minimum_score
    filtered_result["limite"] = limit
    filtered_result["clients_retournes"] = len(filtered_clients)
    filtered_result["clients"] = filtered_clients
    return filtered_result
