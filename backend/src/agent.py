import json
import os

import httpx
from groq import APIStatusError, Groq
from dotenv import load_dotenv

from data_lineage import prune_public_data
from data_quality import sales_warnings
from chart_data import find_latest_chartable_exchange
from tools import ExcelTools


load_dotenv()


TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "prevoir_ventes",
            "description": "Prévoit les trois prochains mois de ventes à partir d’un historique mensuel. Explique les erreurs de validation et l’incertitude si disponible.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "diagnostiquer_variation_ca",
            "description": "Décompose l’évolution du chiffre d’affaires entre deux mois. Si seul le mois analysé est connu, omets le mois de référence. Les contributions quantifiées ne prouvent pas de causes commerciales.",
            "parameters": {"type": "object", "properties": {"mois_reference":{"type":"string","description":"Mois de référence AAAA-MM"},"mois_analyse":{"type":"string","description":"Mois analysé AAAA-MM"}}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "analyser_qualite_donnees",
            "description": "Vérifie la qualité du fichier Excel et explique les anomalies.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "informations_generales",
            "description": "Retourne le nombre de lignes, le nombre de colonnes, les noms des colonnes et les types de donnees du fichier Excel.",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "statistiques",
            "description": "Retourne les statistiques descriptives du fichier Excel.",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "chiffre_affaires_total",
            "description": "Calcule le chiffre d'affaires total.",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "meilleurs_clients",
            "description": "Retourne les clients classes par chiffre d'affaires total decroissant.",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "evolution_mensuelle",
            "description": "Retourne l'evolution mensuelle du chiffre d'affaires.",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "produits_moins_vendus",
            "description": "Trouve les produits avec les quantites vendues les plus faibles.",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "clients_inactifs",
            "description": "Detecte les clients avec les achats les plus anciens selon la colonne Date.",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "top_ventes",
            "description": "Affiche les meilleures ventes individuelles selon le chiffre d'affaires.",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "ventes_par_periode",
            "description": "Analyse les ventes entre deux dates incluses. Les dates doivent etre au format AAAA-MM-JJ.",
            "parameters": {
                "type": "object",
                "properties": {
                    "date_debut": {
                        "type": "string",
                        "description": "Date de debut au format AAAA-MM-JJ."
                    },
                    "date_fin": {
                        "type": "string",
                        "description": "Date de fin au format AAAA-MM-JJ."
                    }
                },
                "required": ["date_debut", "date_fin"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "comparaison_mois",
            "description": "Compare le chiffre d'affaires de deux mois. Les mois doivent etre au format AAAA-MM.",
            "parameters": {
                "type": "object",
                "properties": {
                    "mois_1": {
                        "type": "string",
                        "description": "Premier mois au format AAAA-MM."
                    },
                    "mois_2": {
                        "type": "string",
                        "description": "Deuxieme mois au format AAAA-MM."
                    }
                },
                "required": ["mois_1", "mois_2"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "simuler_ca",
            "description": (
                "Simule le chiffre d'affaires projete en appliquant une variation "
                "en pourcentage au prix et a la quantite vendue."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "variation_prix": {
                        "type": "number",
                        "description": (
                            "Variation du prix en pourcentage, positive pour une "
                            "hausse et negative pour une baisse. Utiliser 0 si "
                            "la variation du prix n'est pas mentionnee."
                        )
                    },
                    "variation_quantite": {
                        "type": "number",
                        "description": (
                            "Variation de la quantite vendue en pourcentage, positive "
                            "pour une hausse et negative pour une baisse. Utiliser 0 "
                            "si la variation de la quantite n'est pas mentionnee."
                        )
                    }
                },
                "required": ["variation_prix", "variation_quantite"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "clients_a_risque",
            "description": (
                "Detecte les clients dont l'activite se degrade entre les deux "
                "mois les plus recents des fichiers selectionnes. Retourne un "
                "score transparent, un segment et les indicateurs qui expliquent le risque."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "seuil_score": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": 100,
                        "description": "Score minimum des clients a retourner."
                    },
                    "limite": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 100,
                        "description": "Nombre maximum de clients a retourner."
                    },
                    "client": {
                        "type": "string",
                        "description": (
                            "Nom du client a expliquer lorsque l'utilisateur pose "
                            "une question sur un client precis."
                        )
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_alert",
            "description": (
                "Cree ou remplace dans PostgreSQL une regle persistante qui "
                "signale une baisse mensuelle du chiffre d'affaires superieure "
                "ou egale au seuil demande par l'utilisateur."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "threshold": {
                        "type": "number",
                        "minimum": 0,
                        "maximum": 100,
                        "description": "Seuil de baisse du chiffre d'affaires en pourcentage."
                    },
                    "alert_type": {
                        "type": "string",
                        "enum": ["baisse_ca_mensuel"],
                        "description": "Type de regle actuellement pris en charge."
                    }
                },
                "required": ["threshold"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_alerts",
            "description": "Recupere toutes les regles d'alerte persistantes depuis PostgreSQL.",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "delete_alert",
            "description": (
                "Supprime une regle d'alerte persistante. Si une seule regle "
                "existe, les parametres peuvent etre omis."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "alert_id": {
                        "type": "string",
                        "description": "Identifiant exact de la regle si disponible."
                    },
                    "alert_type": {
                        "type": "string",
                        "enum": ["baisse_ca_mensuel"],
                        "description": "Type de la regle a supprimer."
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "evaluate_alerts",
            "description": (
                "Evalue toutes les regles d'alerte persistantes sur le fichier "
                "Excel actif et retourne les baisses mensuelles detectees."
            ),
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_annotation",
            "description": (
                "Enregistre une annotation persistante associee au fichier Excel "
                "actif. Utilise cet outil quand l'utilisateur demande d'ajouter, "
                "de noter ou de memoriser un commentaire sur une periode, une "
                "donnee, un graphique ou une reponse."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "target_label": {
                        "type": "string",
                        "description": (
                            "Cible concise mentionnee par l'utilisateur, par exemple "
                            "mars, 2026-03, Client A ou evolution mensuelle."
                        )
                    },
                    "comment": {
                        "type": "string",
                        "description": "Texte exact de la note a enregistrer."
                    },
                    "target_type": {
                        "type": "string",
                        "enum": ["data_point", "chart", "response"],
                        "description": (
                            "Type de cible. Utiliser data_point pour une periode, "
                            "un client ou une valeur."
                        )
                    }
                },
                "required": ["target_label", "comment"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_annotations",
            "description": (
                "Recupere depuis PostgreSQL les annotations persistantes du "
                "fichier Excel actif, eventuellement filtrees par cible."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "target_label": {
                        "type": "string",
                        "description": (
                            "Cible a rechercher, par exemple mars, 2026-03 ou Client A. "
                            "Omettre pour recuperer toutes les annotations du fichier."
                        )
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "delete_annotation",
            "description": (
                "Supprime une annotation persistante du fichier Excel actif. "
                "La suppression peut cibler son identifiant, sa cible ou son commentaire."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "annotation_id": {
                        "type": "string",
                        "description": "Identifiant exact de l'annotation si disponible."
                    },
                    "target_label": {
                        "type": "string",
                        "description": "Cible de l'annotation a supprimer."
                    },
                    "comment": {
                        "type": "string",
                        "description": "Tout ou partie du commentaire a supprimer."
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "generate_chart",
            "description": (
                "Configure un graphique a partir des donnees produites par "
                "un outil Excel dans la demande actuelle ou dans un echange "
                "precedent. Utilise cet outil pour toute demande de graphique, "
                "meme si le type est exprime avec une faute d'orthographe."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "chart_type": {
                        "type": "string",
                        "enum": [
                            "barres",
                            "ligne",
                            "camembert",
                            "histogramme"
                        ],
                        "description": "Type de graphique demande."
                    },
                    "data_source": {
                        "type": "string",
                        "enum": [
                            "resultat_precedent",
                            "chiffre_affaires_clients",
                            "evolution_mensuelle",
                            "produits_moins_vendus",
                            "meilleures_ventes",
                            "clients_risque"
                        ],
                        "description": (
                            "Donnees a representer. Utilise resultat_precedent uniquement "
                            "pour une demande comme 'montre-moi ca en camembert'."
                        )
                    }
                },
                "required": ["chart_type", "data_source"]
            }
        }
    }
]

POSSIBLE_QUESTIONS = [
    "Quel est le chiffre d'affaires total ?",
    "Qui est le meilleur client ?",
    "Quels sont les produits les moins vendus ?",
    "Quels sont les clients inactifs ?",
    "Affiche les meilleures ventes individuelles.",
    "Analyse les ventes entre 2026-01-01 et 2026-02-28.",
    "Compare janvier 2026 et fevrier 2026.",
    "Montre l'evolution mensuelle des ventes.",
    "Simule le CA avec une hausse de prix de 10 % et une baisse des quantites de 20 %.",
    "Quels clients sont a risque et pourquoi ?",
    "Alerte-moi si le CA mensuel baisse de plus de 10 %.",
    "Quelles sont mes alertes ?",
    "Verifie les alertes sur ce fichier.",
    "Ajoute une note sur mars : campagne marketing.",
    "Quelles annotations sont associees a mars ?"
]


class ExcelAgent:
    def __init__(self, excel_file, risk_files=None):
        api_key = os.getenv("GROQ_API_KEY")

        if not api_key:
            raise ValueError("La variable d'environnement GROQ_API_KEY est manquante.")

        self.http_client = httpx.Client(
            trust_env=False,
            timeout=10.0
        )

        self.client = Groq(
            api_key=api_key,
            max_retries=0,
            http_client=self.http_client
        )

        self.model = os.getenv(
            "MODEL_NAME",
            "llama-3.3-70b-versatile"
        )

        self.tools = ExcelTools(excel_file, risk_files=risk_files)

    def unknown_tool_response(self):
        """
        Propose des reformulations lorsque la question ne correspond a aucun outil.
        """
        lines = [
            "Je n'ai pas bien compris quelle analyse Excel effectuer.",
            "Essayez de reformuler votre question, par exemple :"
        ]

        for question in POSSIBLE_QUESTIONS:
            lines.append(f"- {question}")

        return "\n".join(lines)

    def build_context(self, history):
        """
        Construit un contexte court a partir des derniers echanges.
        """
        if not history:
            return ""

        lines = ["Contexte recent de la conversation :"]

        for exchange in reversed(history):
            lines.append(f"Question precedente : {exchange.get('question', '')}")
            lines.append(f"Reponse precedente : {exchange.get('reponse', '')}")
            lines.append(f"Outil utilise : {exchange.get('outil', '')}")

        return "\n".join(lines)

    @staticmethod
    def format_number_fr(value):
        number = float(value)
        decimals = 0 if number.is_integer() else 2
        return f"{number:,.{decimals}f}".replace(",", " ").replace(".", ",")

    @classmethod
    def simulation_response(cls, result):
        price_change = float(result.get("variation_prix", 0))
        quantity_change = float(result.get("variation_quantite", 0))
        difference = float(result.get("difference", 0))
        total_change = float(result.get("variation_totale", 0))

        def variation_text(value, subject, unchanged):
            percentage = cls.format_number_fr(abs(value))
            if value > 0:
                return f"une hausse {subject} de {percentage} %"
            if value < 0:
                return f"une baisse {subject} de {percentage} %"
            return unchanged

        price_text = variation_text(price_change, "du prix", "un prix inchangé")
        quantity_text = variation_text(
            quantity_change,
            "de la quantité vendue",
            "une quantité vendue inchangée",
        )
        direction = "une hausse" if difference >= 0 else "une baisse"
        signed_change = "+" if total_change > 0 else ""

        return (
            f"Avec {price_text} et {quantity_text}, le chiffre d'affaires "
            f"passerait de {cls.format_number_fr(result['ca_actuel'])} DH à "
            f"{cls.format_number_fr(result['ca_projete'])} DH. Cela représente "
            f"{direction} de {cls.format_number_fr(abs(difference))} DH "
            f"({signed_change}{cls.format_number_fr(total_change)} %)."
        )

    def ask_with_details(self, question, history=None):
        """
        Repond a une question avec le tool calling natif de Groq.
        Gere aussi les questions combinees et les questions mal comprises.
        """
        context = self.build_context(history)
        system_content = (
            "Tu es un assistant d'analyse Excel. "
            "Utilise les outils disponibles lorsque la question demande une analyse du fichier. "
            "Si la question contient plusieurs demandes, appelle les outils necessaires. "
            "Pour toute demande de visualisation, appelle generate_chart, sauf dans un diagnostic "
            "qui utilise le graphique en cascade de son écran dédié. "
            "Pour expliquer une variation du chiffre d’affaires, appelle diagnostiquer_variation_ca. "
            "Distingue les contributions mesurées des hypothèses commerciales que les données ne permettent pas de vérifier. "
            "Pour une prévision, appelle prevoir_ventes. Pour la qualité du fichier, appelle analyser_qualite_donnees. "
            "Si la demande precise de nouvelles donnees a afficher, appelle aussi l'outil "
            "d'analyse correspondant dans la meme reponse : par exemple meilleurs_clients "
            "pour un graphique du chiffre d'affaires par client et evolution_mensuelle pour "
            "un graphique mensuel. Appelle uniquement generate_chart lorsque l'utilisateur "
            "fait explicitement reference au resultat precedent avec des expressions comme "
            "ca, cela, ce resultat ou le graphique precedent. "
            "Pour une demande sur les clients a risque, appelle clients_a_risque. "
            "Si l'utilisateur nomme un client precis, transmets obligatoirement son "
            "nom dans le parametre client. "
            "Pour toute question hypothétique sur une hausse ou une baisse du prix, "
            "de la quantité ou du chiffre d'affaires, appelle simuler_ca. Si une seule "
            "variation est indiquée, utilise 0 pour celle qui n'est pas mentionnée. "
            "Pour ajouter une note, appelle create_annotation en separant la cible du "
            "commentaire. Pour consulter des notes, appelle get_annotations. Pour "
            "supprimer une note, appelle delete_annotation. Ces outils utilisent le "
            "fichier actif et ne dependent jamais de la session de conversation. "
            "Pour creer une regle d'alerte, appelle create_alert avec le seuil demande. "
            "Pour consulter ou supprimer les regles, appelle get_alerts ou delete_alert. "
            "Pour verifier si les regles sont declenchees sur le fichier actif, appelle "
            "evaluate_alerts. Les regles sont persistantes dans PostgreSQL et ne "
            "dependent jamais de la session de conversation. "
            "Explique chaque client retourne dans un paragraphe distinct en t'appuyant "
            "uniquement sur son score et les indicateurs fournis par l'outil. Commence "
            "par une conclusion simple, puis explique les deux ou trois signaux les plus "
            "importants et mentionne un signal stable lorsqu'il nuance le risque. "
            "N'invente jamais une cause absente des donnees. "
            "Pour les outils qui demandent des dates, extrais les dates depuis la question. "
            "Si la question fait reference a un echange precedent, utilise le contexte recent. "
            "Si aucun outil ne correspond a la question, n'invente pas de reponse. "
            "Reponds en francais de maniere naturelle et concise."
        )

        if context:
            system_content = f"{system_content}\n\n{context}"

        messages = [
            {
                "role": "system",
                "content": system_content
            },
            {
                "role": "user",
                "content": question
            }
        ]

        try:
            first_completion = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
                temperature=0
            )

            assistant_message = first_completion.choices[0].message
            tool_calls = assistant_message.tool_calls or []

            if not tool_calls:
                return {
                    "question": question,
                    "outil": "unknown_tool",
                    "donnees_brutes": None,
                    "reponse": self.unknown_tool_response(),
                    "questions_suggerees": POSSIBLE_QUESTIONS[:3]
                }

            messages.append({
                "role": "assistant",
                "content": assistant_message.content,
                "tool_calls": [tool_call.model_dump() for tool_call in tool_calls]
            })

            used_tools = []
            sources = []
            raw_results = {}
            analysis_results = {}
            chart_type = None
            chart_data = None
            previous_chart_exchange = find_latest_chartable_exchange(history)
            has_analysis_call = any(
                tool_call.function.name != "generate_chart"
                for tool_call in tool_calls
            )

            for tool_call in tool_calls:
                tool_name = tool_call.function.name
                arguments = json.loads(tool_call.function.arguments or "{}")

                if tool_name == "generate_chart":
                    chart_type = arguments.get("chart_type")
                    data_source = arguments.get("data_source", "resultat_precedent")
                    chart_sources = {
                        "chiffre_affaires_clients": "meilleurs_clients",
                        "evolution_mensuelle": "evolution_mensuelle",
                        "produits_moins_vendus": "produits_moins_vendus",
                        "meilleures_ventes": "top_ventes",
                        "clients_risque": "clients_a_risque",
                    }
                    source_tool = chart_sources.get(data_source)
                    if source_tool:
                        chart_data = self.tools.get_tool(source_tool, {})
                    elif previous_chart_exchange:
                        chart_data = previous_chart_exchange.get("donnees_brutes")
                    has_chart_data = bool(
                        has_analysis_call or chart_data is not None
                    )
                    result = {
                        "chart_type": chart_type,
                        "data_source": data_source,
                        "status": (
                            "graphique_configure"
                            if has_chart_data
                            else "aucune_donnee_graphique"
                        ),
                        "donnees": chart_data,
                    }
                else:
                    result = self.tools.get_tool(tool_name, arguments)
                    analysis_results[tool_name] = result
                    if tool_name == "diagnostiquer_variation_ca" and isinstance(result, dict):
                        sources.extend(result["sources"])
                    if hasattr(self.tools, 'sources_for'):
                        sources.extend(self.tools.sources_for(tool_name, result))

                used_tools.append(tool_name)
                raw_results[tool_name] = result

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(prune_public_data(result), ensure_ascii=False, default=str)
                })

            final_instruction = (
                "Reponds exclusivement avec un objet JSON contenant une reponse naturelle "
                "et une liste questions_suggerees de trois questions courtes, pertinentes "
                "et realisables avec les outils Excel disponibles. Utilise obligatoirement "
                "les resultats exacts renvoyes par les outils et ne donne jamais une reponse "
                "generique demandant d'analyser des donnees deja analysees."
            )
            if "clients_a_risque" in used_tools:
                final_instruction += (
                    " Dans reponse, commence par dire clairement si le client presente "
                    "un risque et son niveau. Explique ensuite en langage simple les deux "
                    "ou trois variations qui contribuent le plus au score. Mentionne un "
                    "indicateur stable s'il apporte une nuance. Evite l'inventaire de tous "
                    "les champs techniques et n'invente aucune cause absente des donnees. "
                    "Pour plusieurs clients, utilise un paragraphe distinct par client."
                )

            messages.append({
                "role": "user",
                "content": final_instruction
            })

            final_completion = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                response_format={"type": "json_object"},
                temperature=0.3
            )

            final_content = final_completion.choices[0].message.content.strip()
            try:
                final_result = json.loads(final_content)
                response = (
                    final_result.get("reponse")
                    or final_result.get("reponse_naturelle")
                    or final_content
                )
                suggestions = final_result.get("questions_suggerees", [])[:3]
                suggestions = [item for item in suggestions if isinstance(item, str)]
            except json.JSONDecodeError:
                response = final_content
                suggestions = []

            simulation_result = analysis_results.get("simuler_ca")
            if isinstance(simulation_result, dict):
                response = self.simulation_response(simulation_result)

            if analysis_results:
                data_output = (
                    next(iter(analysis_results.values()))
                    if len(analysis_results) == 1
                    else analysis_results
                )
            elif chart_type and chart_data is not None:
                data_output = chart_data
            else:
                data_output = None

            return {
                "question": question,
                "outil": used_tools[0] if len(used_tools) == 1 else used_tools,
                "donnees_brutes": data_output,
                "reponse": response,
                "questions_suggerees": suggestions,
                "sources": sources,
                "warnings": sales_warnings(getattr(self.tools, 'df', {}), ["Date", "Client", "Chiffre_Affaires"]) if sources else [],
                "graphique": chart_type
            }

        except APIStatusError as e:
            raise RuntimeError(f"Erreur API Groq : {e.status_code}") from e
