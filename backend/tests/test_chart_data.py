import sys
from pathlib import Path
from types import SimpleNamespace


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agent import ExcelAgent, TOOL_DEFINITIONS
from chart_data import extract_chart_data, find_latest_chartable_exchange


def test_generate_chart_is_available_to_the_llm():
    tool = next(
        definition
        for definition in TOOL_DEFINITIONS
        if definition["function"]["name"] == "generate_chart"
    )

    chart_types = tool["function"]["parameters"]["properties"][
        "chart_type"
    ]["enum"]
    assert chart_types == [
        "barres",
        "ligne",
        "camembert",
        "histogramme",
    ]


def test_previous_chart_data_can_be_reused():
    chartable_exchange = {
        "donnees_brutes": [
            {"client": "Client A", "chiffre_affaires": 10000},
            {"client": "Client B", "chiffre_affaires": 5000},
        ]
    }
    history = [
        {"donnees_brutes": 15000},
        chartable_exchange,
    ]

    assert find_latest_chartable_exchange(history) == chartable_exchange
    assert extract_chart_data(chartable_exchange)[1:] == (
        "client",
        "chiffre_affaires",
    )


def test_client_risk_scores_can_be_displayed_as_a_chart():
    exchange = {
        "donnees_brutes": {
            "clients": [
                {"client": "Client A", "score_risque": 80},
                {"client": "Client B", "score_risque": 45},
            ]
        }
    }

    assert extract_chart_data(exchange)[1:] == (
        "client",
        "score_risque",
    )


class FakeToolCall:
    id = "chart-call"
    function = SimpleNamespace(
        name="generate_chart",
        arguments='{"chart_type": "camembert"}',
    )

    def model_dump(self):
        return {
            "id": self.id,
            "type": "function",
            "function": {
                "name": self.function.name,
                "arguments": self.function.arguments,
            },
        }


class FakeCompletions:
    def __init__(self):
        self.call_count = 0

    def create(self, **kwargs):
        self.call_count += 1
        if self.call_count == 1:
            message = SimpleNamespace(
                content=None,
                tool_calls=[FakeToolCall()],
            )
        else:
            message = SimpleNamespace(
                content=(
                    '{"reponse": "Le graphique est maintenant en camembert.", '
                    '"questions_suggerees": []}'
                ),
                tool_calls=None,
            )
        return SimpleNamespace(
            choices=[SimpleNamespace(message=message)]
        )


def test_chart_tool_reuses_previous_data_without_excel_analysis():
    previous_exchange = {
        "question": "Qui sont les meilleurs clients ?",
        "outil": "meilleurs_clients",
        "reponse": "Client A est premier.",
        "donnees_brutes": [
            {"client": "Client A", "chiffre_affaires": 10000},
            {"client": "Client B", "chiffre_affaires": 5000},
        ],
    }
    agent = ExcelAgent.__new__(ExcelAgent)
    agent.model = "modele-de-test"
    agent.client = SimpleNamespace(
        chat=SimpleNamespace(completions=FakeCompletions())
    )
    agent.tools = None

    result = agent.ask_with_details(
        "montre moi ca en cmbert",
        history=[previous_exchange],
    )

    assert result["outil"] == "generate_chart"
    assert result["graphique"] == "camembert"
    assert result["donnees_brutes"] == previous_exchange["donnees_brutes"]


def test_chart_tool_loads_the_data_source_selected_by_the_llm():
    FakeToolCall.function = SimpleNamespace(
        name="generate_chart",
        arguments=(
            '{"chart_type": "barres", '
            '"data_source": "chiffre_affaires_clients"}'
        ),
    )
    client_rows = [
        {"client": "Client A", "chiffre_affaires": 10000},
        {"client": "Client B", "chiffre_affaires": 5000},
    ]
    agent = ExcelAgent.__new__(ExcelAgent)
    agent.model = "modele-de-test"
    agent.client = SimpleNamespace(
        chat=SimpleNamespace(completions=FakeCompletions())
    )
    agent.tools = SimpleNamespace(
        get_tool=lambda name, arguments: client_rows
    )

    result = agent.ask_with_details(
        "Affiche le chiffre d'affaires de chaque client en barres.",
        history=[],
    )

    assert result["outil"] == "generate_chart"
    assert result["graphique"] == "barres"
    assert result["donnees_brutes"] == client_rows
