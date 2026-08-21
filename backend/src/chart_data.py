def extract_chart_data(exchange):
    if not exchange:
        return None

    raw = exchange.get("donnees_brutes")
    candidates = raw.values() if isinstance(raw, dict) else [raw]

    for candidate in candidates:
        if not isinstance(candidate, list) or not candidate:
            continue
        if not isinstance(candidate[0], dict):
            continue
        if {"mois", "chiffre_affaires"}.issubset(candidate[0]):
            return candidate, "mois", "chiffre_affaires"
        if {"client", "chiffre_affaires"}.issubset(candidate[0]):
            return candidate, "client", "chiffre_affaires"
        if {"produit", "quantite_vendue"}.issubset(candidate[0]):
            return candidate, "produit", "quantite_vendue"
        if {"client", "score_risque"}.issubset(candidate[0]):
            return candidate, "client", "score_risque"
    return None


def find_latest_chartable_exchange(history):
    return next(
        (exchange for exchange in history or [] if extract_chart_data(exchange)),
        None,
    )
