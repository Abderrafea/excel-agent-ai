import sys
from pathlib import Path
from types import SimpleNamespace


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agent import ExcelAgent, TOOL_DEFINITIONS


class RiskToolCall:
    id = "risk-call"
    function = SimpleNamespace(
        name="clients_a_risque",
        arguments='{"seuil_score": 60, "limite": 5}',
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


class RiskCompletions:
    def __init__(self):
        self.call_count = 0

    def create(self, **kwargs):
        self.call_count += 1
        if self.call_count == 1:
            message = SimpleNamespace(
                content=None,
                tool_calls=[RiskToolCall()],
            )
        else:
            message = SimpleNamespace(
                content=(
                    '{"reponse": "Client A presente un risque eleve car son '
                    'chiffre d affaires a baisse de 80 %.", '
                    '"questions_suggerees": []}'
                ),
                tool_calls=None,
            )
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class RiskTools:
    def get_tool(self, tool_name, arguments):
        assert tool_name == "clients_a_risque"
        assert arguments == {"seuil_score": 60, "limite": 5}
        return {
            "periode_precedente": "2026-01",
            "periode_recente": "2026-02",
            "nombre_clients": 1,
            "resume": {"eleve": 1, "moyen": 0, "faible": 0, "nouveau": 0},
            "clients": [{
                "client": "Client A",
                "score_risque": 75,
                "baisse_ca_pourcentage": 80,
            }],
        }


def test_risk_tool_is_available_to_the_llm():
    definition = next(
        item
        for item in TOOL_DEFINITIONS
        if item["function"]["name"] == "clients_a_risque"
    )

    properties = definition["function"]["parameters"]["properties"]
    assert set(properties) == {"seuil_score", "limite", "client"}


def test_agent_returns_a_natural_explanation_for_client_risk():
    agent = ExcelAgent.__new__(ExcelAgent)
    agent.model = "modele-de-test"
    agent.client = SimpleNamespace(
        chat=SimpleNamespace(completions=RiskCompletions())
    )
    agent.tools = RiskTools()

    result = agent.ask_with_details(
        "Quels clients sont a risque et pourquoi ?",
        history=[],
    )

    assert result["outil"] == "clients_a_risque"
    assert result["donnees_brutes"]["clients"][0]["client"] == "Client A"
    assert "risque eleve" in result["reponse"]
