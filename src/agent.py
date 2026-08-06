import json
import os

import httpx
from groq import APIStatusError, Groq
from dotenv import load_dotenv

from chart_data import find_latest_chartable_exchange
from tools import ExcelTools


load_dotenv()


TOOL_DEFINITIONS = [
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
                            "hausse et negative pour une baisse."
                        )
                    },
                    "variation_quantite": {
                        "type": "number",
                        "description": (
                            "Variation de la quantite vendue en pourcentage, positive "
                            "pour une hausse et negative pour une baisse."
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
                    }
                },
                "required": ["chart_type"]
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
    "Quels clients sont a risque et pourquoi ?"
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

    def ask(self, question):
        details = self.ask_with_details(question)

        if details["outil"]:
            print(f"\n[Outil utilise] -> {details['outil']}")

        return details["reponse"]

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
            "Pour toute demande de visualisation, appelle generate_chart. "
            "Si elle fait reference au resultat precedent, appelle uniquement generate_chart. "
            "Pour une demande sur les clients a risque, appelle clients_a_risque. "
            "Explique chaque client retourne dans un paragraphe distinct en citant "
            "uniquement son score et les indicateurs fournis par l'outil. "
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
            raw_results = {}
            analysis_results = {}
            chart_type = None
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
                    has_chart_data = bool(
                        has_analysis_call or previous_chart_exchange
                    )
                    result = {
                        "chart_type": chart_type,
                        "status": (
                            "graphique_configure"
                            if has_chart_data
                            else "aucune_donnee_graphique"
                        )
                    }
                else:
                    result = self.tools.get_tool(tool_name, arguments)
                    analysis_results[tool_name] = result

                used_tools.append(tool_name)
                raw_results[tool_name] = result

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result, ensure_ascii=False, default=str)
                })

            final_instruction = (
                "Reponds exclusivement avec un objet JSON contenant une reponse naturelle "
                "et une liste questions_suggerees de trois questions courtes, pertinentes "
                "et realisables avec les outils Excel disponibles."
            )
            if "clients_a_risque" in used_tools:
                final_instruction += (
                    " Dans reponse, consacre un paragraphe distinct a chaque client "
                    "retourne, separe les paragraphes par deux retours a la ligne, "
                    "repete ses indicateurs exacts et n'utilise pas l'expression "
                    "les memes raisons."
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
                response = final_result.get("reponse", final_content)
                suggestions = final_result.get("questions_suggerees", [])[:3]
                suggestions = [item for item in suggestions if isinstance(item, str)]
            except json.JSONDecodeError:
                response = final_content
                suggestions = []

            if analysis_results:
                data_output = (
                    next(iter(analysis_results.values()))
                    if len(analysis_results) == 1
                    else analysis_results
                )
            elif chart_type and previous_chart_exchange:
                data_output = previous_chart_exchange.get("donnees_brutes")
            else:
                data_output = None

            return {
                "question": question,
                "outil": used_tools[0] if len(used_tools) == 1 else used_tools,
                "donnees_brutes": data_output,
                "reponse": response,
                "questions_suggerees": suggestions,
                "graphique": chart_type
            }

        except APIStatusError as e:
            raise RuntimeError(f"Erreur API Groq : {e.status_code}") from e
