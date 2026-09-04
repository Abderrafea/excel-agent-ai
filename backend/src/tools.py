from pathlib import Path
import re
import unicodedata

import pandas as pd

from memory import (
    delete_alert as delete_stored_alert,
    delete_annotation as delete_stored_annotation,
    get_alerts as get_stored_alerts,
    get_annotations as get_stored_annotations,
    save_alert,
    save_annotation,
)
from data_lineage import analysis_references
from data_quality import clean_sales, report_quality
from workbook_reader import read_sales
from forecasting import forecast
from sales_diagnosis import diagnose
from risk_analysis import analyze_client_risk, filter_risk_result


FRENCH_MONTHS = {
    "janvier": 1,
    "fevrier": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "aout": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "decembre": 12,
}


def normalize_annotation_text(value):
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(
        character
        for character in text
        if not unicodedata.combining(character)
    )
    return re.sub(r"\s+", " ", text).strip().lower()


class ExcelTools:
    def __init__(self, file_path, risk_files=None):
        self.file_path = file_path
        self.risk_files = list(risk_files or [file_path])

        if isinstance(file_path, (str, Path)):
            path = Path(file_path)
            if not path.exists():
                raise FileNotFoundError(f"Fichier '{path}' introuvable.")

        self.raw_sales = read_sales(file_path)
        self.df = clean_sales(self.raw_sales)

    def analyser_qualite_donnees(self, offset=0, limit=100):
        return report_quality(self.raw_sales, self.df, offset, limit)

    def diagnostiquer_variation_ca(self, mois_reference=None, mois_analyse=None):
        try:
            return diagnose(self.df, self.file_path, mois_reference, mois_analyse)
        except (ValueError, TypeError) as error:
            return str(error)

    def prevoir_ventes(self):
        try:
            return forecast(self.df)
        except ValueError as error:
            return str(error)

    def sources_for(self, tool, result):
        return analysis_references(self.df, self.file_path, tool, result)

    def check_columns(self, columns):
        for column in columns:
            if column not in self.df.columns:
                return f"Colonne '{column}' introuvable."
        return None

    def informations_generales(self):
        """
        Retourne les informations generales du fichier Excel.
        """
        return {
            "lignes": self.df.shape[0],
            "colonnes": self.df.shape[1],
            "noms_colonnes": list(self.df.columns),
            "types_donnees": self.df.dtypes.astype(str).to_dict()
        }

    def statistiques(self):
        """
        Retourne les statistiques descriptives.
        """
        return self.df.describe(include="all").fillna("").to_dict()

    def chiffre_affaires_total(self):
        """
        Retourne le chiffre d'affaires total.
        """
        error = self.check_columns(["Chiffre_Affaires"])
        if error:
            return error

        total = self.df["Chiffre_Affaires"].sum()

        return round(float(total), 2)

    def meilleurs_clients(self):
        """
        Retourne les clients classes par chiffre d'affaires.
        """
        error = self.check_columns(["Client", "Chiffre_Affaires"])
        if error:
            return error

        resultat = (
            self.df.dropna(subset=["Chiffre_Affaires"]).groupby("Client")["Chiffre_Affaires"]
            .sum()
            .sort_values(ascending=False)
        )

        return [
            {
                "client": client,
                "chiffre_affaires": round(float(chiffre_affaires), 2)
            }
            for client, chiffre_affaires in resultat.items()
        ]

    def evolution_mensuelle(self):
        """
        Retourne le chiffre d'affaires mensuel.
        """
        error = self.check_columns(["Date", "Chiffre_Affaires"])
        if error:
            return error

        df = self.df.copy()
        df["Date"] = pd.to_datetime(df["Date"])
        df["Mois"] = df["Date"].dt.to_period("M")

        resultat = df.dropna(subset=["Chiffre_Affaires"]).groupby("Mois")["Chiffre_Affaires"].sum()

        return [
            {
                "mois": str(mois),
                "chiffre_affaires": round(float(chiffre_affaires), 2)
            }
            for mois, chiffre_affaires in resultat.items()
        ]

    def produits_moins_vendus(self):
        """
        Retourne les produits avec les quantites vendues les plus faibles.
        """
        error = self.check_columns(["Produit", "Quantite"])
        if error:
            error = self.check_columns(["Produit", "Quantité"])
            quantity_column = "Quantité"
            if error:
                return error
        else:
            quantity_column = "Quantite"

        resultat = (
            self.df.dropna(subset=[quantity_column]).groupby("Produit")[quantity_column]
            .sum()
            .sort_values(ascending=True)
        )

        return [
            {
                "produit": produit,
                "quantite_vendue": int(quantite)
            }
            for produit, quantite in resultat.items()
        ]

    def clients_inactifs(self):
        """
        Retourne les clients avec les achats les plus anciens.
        """
        error = self.check_columns(["Client", "Date"])
        if error:
            return error

        df = self.df.copy()
        df["Date"] = pd.to_datetime(df["Date"])
        derniere_date = df["Date"].max()
        resultat = df.groupby("Client")["Date"].max().sort_values(ascending=True)

        return [
            {
                "client": client,
                "dernier_achat": date.strftime("%Y-%m-%d"),
                "jours_depuis_dernier_achat": int((derniere_date - date).days)
            }
            for client, date in resultat.items()
        ]

    def top_ventes(self):
        """
        Retourne les meilleures ventes individuelles.
        """
        error = self.check_columns(["Date", "Client", "Produit", "Chiffre_Affaires"])
        if error:
            return error

        df = self.df.dropna(subset=["Date", "Client", "Produit", "Chiffre_Affaires"]).sort_values("Chiffre_Affaires", ascending=False)

        return [
            {
                "date": pd.to_datetime(row["Date"]).strftime("%Y-%m-%d"),
                "client": row["Client"],
                "produit": row["Produit"],
                "chiffre_affaires": round(float(row["Chiffre_Affaires"]), 2)
            }
            for _, row in df.head(5).iterrows()
        ]

    def ventes_par_periode(self, date_debut, date_fin):
        """
        Retourne les ventes entre deux dates incluses.
        """
        error = self.check_columns(["Date", "Chiffre_Affaires"])
        if error:
            return error

        df = self.df.copy()
        df["Date"] = pd.to_datetime(df["Date"])
        start = pd.to_datetime(date_debut)
        end = pd.to_datetime(date_fin)
        periode = df.loc[(df["Date"] >= start) & (df["Date"] < end.normalize() + pd.Timedelta(days=1))].dropna(subset=["Chiffre_Affaires"])

        return {
            "date_debut": start.strftime("%Y-%m-%d"),
            "date_fin": end.strftime("%Y-%m-%d"),
            "nombre_ventes": int(len(periode)),
            "chiffre_affaires_total": round(float(periode["Chiffre_Affaires"].sum()), 2)
        }

    def comparaison_mois(self, mois_1, mois_2):
        """
        Compare le chiffre d'affaires de deux mois au format AAAA-MM.
        """
        error = self.check_columns(["Date", "Chiffre_Affaires"])
        if error:
            return error

        df = self.df.copy()
        df["Date"] = pd.to_datetime(df["Date"])
        df["Mois"] = df["Date"].dt.to_period("M").astype(str)

        ca_1 = round(float(df.loc[df["Mois"] == mois_1, "Chiffre_Affaires"].sum()), 2)
        ca_2 = round(float(df.loc[df["Mois"] == mois_2, "Chiffre_Affaires"].sum()), 2)

        return {
            "mois_1": mois_1,
            "chiffre_affaires_mois_1": ca_1,
            "mois_2": mois_2,
            "chiffre_affaires_mois_2": ca_2,
            "difference": round(ca_2 - ca_1, 2)
        }

    def comparer_fichiers(self, autre_fichier):
        """Compare les resultats principaux de deux fichiers Excel."""
        autre = ExcelTools(autre_fichier)
        total_1 = self.chiffre_affaires_total()
        total_2 = autre.chiffre_affaires_total()
        if isinstance(total_1, str) or isinstance(total_2, str):
            return "La colonne Chiffre_Affaires est necessaire dans les deux fichiers."
        variation = 0 if total_1 == 0 else ((total_2 - total_1) / total_1) * 100
        return {
            "chiffre_affaires_fichier_1": total_1,
            "chiffre_affaires_fichier_2": total_2,
            "difference": round(total_2 - total_1, 2),
            "variation_pourcentage": round(variation, 2),
            "evolution_fichier_1": self.evolution_mensuelle(),
            "evolution_fichier_2": autre.evolution_mensuelle()
        }

    def simuler_ca(self, variation_prix=0, variation_quantite=0):
        """Projette le chiffre d affaires selon les variations du prix et de la quantite."""
        error = self.check_columns(["Chiffre_Affaires"])
        if error:
            return error

        variation_prix = float(variation_prix)
        variation_quantite = float(variation_quantite)
        if variation_prix < -100 or variation_quantite < -100:
            return "Les variations ne peuvent pas etre inferieures a -100 %."

        ca_actuel = float(self.df["Chiffre_Affaires"].sum())
        coefficient_prix = 1 + variation_prix / 100
        coefficient_quantite = 1 + variation_quantite / 100
        ca_projete = ca_actuel * coefficient_prix * coefficient_quantite

        return {
            "ca_actuel": round(ca_actuel, 2),
            "variation_prix": variation_prix,
            "variation_quantite": variation_quantite,
            "ca_projete": round(ca_projete, 2),
            "difference": round(ca_projete - ca_actuel, 2),
            "variation_totale": round((ca_projete / ca_actuel - 1) * 100, 2) if ca_actuel else 0
        }

    def clients_a_risque(self, seuil_score=30, limite=10, client=None):
        """Detecte et segmente les clients a partir des periodes selectionnees."""
        try:
            result = analyze_client_risk(self.risk_files)
        except ValueError as error:
            return f"Analyse des risques impossible : {error}"

        if client:
            target = normalize_annotation_text(client)
            matches = [
                item
                for item in result["clients"]
                if normalize_annotation_text(item["client"]) == target
            ]
            filtered_result = dict(result)
            filtered_result["client_recherche"] = client
            filtered_result["seuil_score"] = 0
            filtered_result["limite"] = 1
            filtered_result["clients_retournes"] = len(matches)
            filtered_result["clients"] = matches[:1]
            return filtered_result

        return filter_risk_result(
            result,
            minimum_score=seuil_score,
            limit=limite,
        )

    def create_alert(self, threshold, alert_type="baisse_ca_mensuel"):
        """Enregistre ou remplace une regle d'alerte dans PostgreSQL."""
        if alert_type != "baisse_ca_mensuel":
            return {"status": "error", "message": "Type d'alerte non pris en charge."}

        try:
            threshold = float(threshold)
        except (TypeError, ValueError):
            return {"status": "error", "message": "Le seuil doit etre un nombre."}

        if not 0 <= threshold <= 100:
            return {
                "status": "error",
                "message": "Le seuil doit etre compris entre 0 et 100 %.",
            }

        existing = next(
            (
                alert
                for alert in get_stored_alerts()
                if alert.get("type") == alert_type
            ),
            None,
        )
        alert = {"type": alert_type, "seuil": threshold}
        save_alert(alert)
        return {
            "status": "updated" if existing else "created",
            "alert": alert,
        }

    def get_alerts(self):
        """Retourne toutes les regles d'alerte persistantes."""
        alerts = get_stored_alerts()
        return {"status": "found", "count": len(alerts), "alerts": alerts}

    def delete_alert(self, alert_id=None, alert_type=None):
        """Supprime une regle d'alerte persistante sans dependre de la session."""
        alerts = get_stored_alerts()
        if alert_id:
            alerts = [
                alert for alert in alerts if alert.get("alert_id") == alert_id
            ]
        if alert_type:
            alerts = [
                alert for alert in alerts if alert.get("type") == alert_type
            ]

        if not alerts:
            return {"status": "not_found", "deleted": 0}
        if len(alerts) > 1:
            return {
                "status": "ambiguous",
                "deleted": 0,
                "alerts": alerts,
            }

        deleted = alerts[0]
        delete_stored_alert(deleted["alert_id"])
        return {"status": "deleted", "deleted": 1, "alert": deleted}

    def evaluate_alerts(self):
        """Evalue les regles persistantes sur le fichier Excel actif."""
        from alerts import evaluate_alerts as evaluate_saved_alerts

        rules = get_stored_alerts()
        result = evaluate_saved_alerts(self.file_path, rules)
        result["rules_evaluated"] = len(rules)
        return result

    def annotation_file_name(self):
        if isinstance(self.file_path, (str, Path)):
            return Path(self.file_path).name
        name = getattr(self.file_path, "name", "")
        return Path(name).name if name else ""

    def canonical_annotation_target(self, target_label):
        label = str(target_label or "").strip()
        normalized = normalize_annotation_text(label)
        period_match = re.search(r"\b\d{4}-\d{2}\b", normalized)
        if period_match:
            return period_match.group(0)

        month_number = next(
            (
                number
                for month, number in FRENCH_MONTHS.items()
                if re.search(rf"\b{month}\b", normalized)
            ),
            None,
        )
        if month_number and "Date" in self.df.columns:
            dates = pd.to_datetime(self.df["Date"], errors="coerce").dropna()
            periods = sorted({
                str(value.to_period("M"))
                for value in dates
                if value.month == month_number
            })
            if periods:
                return periods[-1]
        return label

    def create_annotation(
        self,
        target_label,
        comment,
        target_type="data_point",
    ):
        file_name = self.annotation_file_name()
        if not file_name:
            return {"status": "error", "message": "Fichier actif non identifie."}
        if target_type not in {"response", "data_point", "chart"}:
            return {"status": "error", "message": "Type de cible invalide."}
        if not str(target_label or "").strip() or not str(comment or "").strip():
            return {
                "status": "error",
                "message": "La cible et le commentaire sont obligatoires.",
            }

        canonical_target = self.canonical_annotation_target(target_label)
        normalized_comment = normalize_annotation_text(comment)
        for annotation in get_stored_annotations(file_name):
            target = annotation.get("target", {})
            if (
                normalize_annotation_text(target.get("label"))
                == normalize_annotation_text(canonical_target)
                and normalize_annotation_text(annotation.get("comment"))
                == normalized_comment
            ):
                return {"status": "already_exists", "annotation": annotation}

        annotation = save_annotation({
            "file_name": file_name,
            "target_type": target_type,
            "target": {
                "label": canonical_target,
                "display_label": str(target_label).strip(),
            },
            "comment": str(comment).strip(),
        })
        return {"status": "created", "annotation": annotation}

    def get_annotations(self, target_label=None):
        file_name = self.annotation_file_name()
        if not file_name:
            return {"status": "error", "message": "Fichier actif non identifie."}

        annotations = get_stored_annotations(file_name)
        canonical_target = None
        if target_label:
            canonical_target = self.canonical_annotation_target(target_label)
            normalized_target = normalize_annotation_text(canonical_target)
            annotations = [
                annotation
                for annotation in annotations
                if normalized_target
                in normalize_annotation_text(
                    " ".join(
                        str(value)
                        for value in annotation.get("target", {}).values()
                    )
                )
            ]

        return {
            "status": "found",
            "file_name": file_name,
            "target_label": canonical_target,
            "count": len(annotations),
            "annotations": annotations,
        }

    def delete_annotation(
        self,
        annotation_id=None,
        target_label=None,
        comment=None,
    ):
        file_name = self.annotation_file_name()
        if not file_name:
            return {"status": "error", "message": "Fichier actif non identifie."}
        if not annotation_id and not target_label and not comment:
            return {
                "status": "error",
                "message": "Indiquez l'identifiant, la cible ou le commentaire.",
            }

        annotations = get_stored_annotations(file_name)
        if annotation_id:
            annotations = [
                annotation
                for annotation in annotations
                if annotation.get("annotation_id") == annotation_id
            ]
        if target_label:
            canonical_target = self.canonical_annotation_target(target_label)
            normalized_target = normalize_annotation_text(canonical_target)
            annotations = [
                annotation
                for annotation in annotations
                if normalized_target
                in normalize_annotation_text(
                    " ".join(
                        str(value)
                        for value in annotation.get("target", {}).values()
                    )
                )
            ]
        if comment:
            normalized_comment = normalize_annotation_text(comment)
            annotations = [
                annotation
                for annotation in annotations
                if normalized_comment
                in normalize_annotation_text(annotation.get("comment"))
            ]

        if not annotations:
            return {"status": "not_found", "deleted": 0}
        if len(annotations) > 1:
            return {
                "status": "ambiguous",
                "deleted": 0,
                "annotations": annotations,
            }

        deleted = annotations[0]
        delete_stored_annotation(deleted["annotation_id"])
        return {"status": "deleted", "deleted": 1, "annotation": deleted}

    def get_tool(self, tool_name, arguments=None):
        """
        Execute l'outil demande.
        """
        tool_name = tool_name.strip().lower()
        arguments = arguments or {}

        outils = {
            "informations_generales": self.informations_generales,
            "statistiques": self.statistiques,
            "prevoir_ventes": self.prevoir_ventes,
            "diagnostiquer_variation_ca": self.diagnostiquer_variation_ca,
            "analyser_qualite_donnees": lambda: self.analyser_qualite_donnees(limit=0),
            "chiffre_affaires_total": self.chiffre_affaires_total,
            "meilleurs_clients": self.meilleurs_clients,
            "evolution_mensuelle": self.evolution_mensuelle,
            "produits_moins_vendus": self.produits_moins_vendus,
            "clients_inactifs": self.clients_inactifs,
            "top_ventes": self.top_ventes,
            "ventes_par_periode": self.ventes_par_periode,
            "comparaison_mois": self.comparaison_mois,
            "simuler_ca": self.simuler_ca,
            "clients_a_risque": self.clients_a_risque,
            "create_alert": self.create_alert,
            "get_alerts": self.get_alerts,
            "delete_alert": self.delete_alert,
            "evaluate_alerts": self.evaluate_alerts,
            "create_annotation": self.create_annotation,
            "get_annotations": self.get_annotations,
            "delete_annotation": self.delete_annotation,
        }

        outil = outils.get(tool_name)

        if outil is None:
            return "Outil inconnu."

        return outil(**arguments)
