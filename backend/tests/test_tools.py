import sys
from io import BytesIO
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tools import ExcelTools


def create_test_file():
    excel_file = BytesIO()
    df = pd.DataFrame(
        [
            {
                "Date": "2026-01-05",
                "Client": "Client A",
                "Produit": "PC",
                "Quantité": 2,
                "Prix_Unitaire": 5000,
                "Chiffre_Affaires": 10000,
            },
            {
                "Date": "2026-01-10",
                "Client": "Client B",
                "Produit": "Souris",
                "Quantité": 10,
                "Prix_Unitaire": 100,
                "Chiffre_Affaires": 1000,
            },
            {
                "Date": "2026-02-03",
                "Client": "Client A",
                "Produit": "Clavier",
                "Quantité": 5,
                "Prix_Unitaire": 300,
                "Chiffre_Affaires": 1500,
            },
            {
                "Date": "2026-02-15",
                "Client": "Client C",
                "Produit": "PC",
                "Quantité": 1,
                "Prix_Unitaire": 5000,
                "Chiffre_Affaires": 5000,
            },
        ]
    )
    df.to_excel(excel_file, index=False)
    excel_file.seek(0)
    return excel_file


def test_informations_generales():
    tools = ExcelTools(create_test_file())
    result = tools.informations_generales()

    assert result["lignes"] == 4
    assert "Client" in result["noms_colonnes"]


def test_chiffre_affaires_total():
    tools = ExcelTools(create_test_file())

    assert tools.chiffre_affaires_total() == 17500


def test_meilleurs_clients():
    tools = ExcelTools(create_test_file())
    result = tools.meilleurs_clients()

    assert result[0] == {"client": "Client A", "chiffre_affaires": 11500}


def test_evolution_mensuelle():
    tools = ExcelTools(create_test_file())
    result = tools.evolution_mensuelle()

    assert result == [
        {"mois": "2026-01", "chiffre_affaires": 11000},
        {"mois": "2026-02", "chiffre_affaires": 6500},
    ]


def test_produits_moins_vendus():
    tools = ExcelTools(create_test_file())
    result = tools.produits_moins_vendus()

    assert result[0] == {"produit": "PC", "quantite_vendue": 3}


def test_clients_inactifs():
    tools = ExcelTools(create_test_file())
    result = tools.clients_inactifs()

    assert result[0]["client"] == "Client B"
    assert result[0]["jours_depuis_dernier_achat"] == 36


def test_top_ventes():
    tools = ExcelTools(create_test_file())
    result = tools.top_ventes()

    assert result[0]["client"] == "Client A"
    assert result[0]["chiffre_affaires"] == 10000


def test_ventes_par_periode():
    tools = ExcelTools(create_test_file())
    result = tools.ventes_par_periode("2026-01-01", "2026-01-31")

    assert result["nombre_ventes"] == 2
    assert result["chiffre_affaires_total"] == 11000


def test_comparaison_mois():
    tools = ExcelTools(create_test_file())
    result = tools.comparaison_mois("2026-01", "2026-02")

    assert result["chiffre_affaires_mois_1"] == 11000
    assert result["chiffre_affaires_mois_2"] == 6500
    assert result["difference"] == -4500


def test_get_tool_with_arguments():
    tools = ExcelTools(create_test_file())
    result = tools.get_tool(
        "ventes_par_periode",
        {"date_debut": "2026-02-01", "date_fin": "2026-02-28"},
    )

    assert result["chiffre_affaires_total"] == 6500


def test_simuler_ca_avec_hausse_du_prix_et_baisse_de_la_quantite():
    tools = ExcelTools(create_test_file())
    result = tools.get_tool(
        "simuler_ca",
        {"variation_prix": 10, "variation_quantite": -20},
    )

    assert result["ca_actuel"] == 17500
    assert result["ca_projete"] == 15400
    assert result["difference"] == -2100
    assert result["variation_totale"] == -12


def test_clients_a_risque_is_available_through_get_tool():
    tools = ExcelTools(create_test_file())
    result = tools.get_tool(
        "clients_a_risque",
        {"seuil_score": 0, "limite": 10},
    )

    assert result["periode_precedente"] == "2026-01"
    assert result["periode_recente"] == "2026-02"
    assert result["clients_retournes"] == 3


def test_clients_a_risque_can_filter_a_named_client():
    tools = ExcelTools(create_test_file())
    result = tools.get_tool(
        "clients_a_risque",
        {"client": "Client A"},
    )

    assert result["client_recherche"] == "Client A"
    assert result["clients_retournes"] == 1
    assert result["clients"][0]["client"] == "Client A"
