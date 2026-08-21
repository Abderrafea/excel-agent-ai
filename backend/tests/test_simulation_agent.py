from types import SimpleNamespace

from agent import ExcelAgent, TOOL_DEFINITIONS


class SimulationToolCall:
    id = "simulation-call"
    function = SimpleNamespace(
        name="simuler_ca",
        arguments='{"variation_prix": 10, "variation_quantite": 0}',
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


class SimulationCompletions:
    def __init__(self):
        self.call_count = 0

    def create(self, **kwargs):
        self.call_count += 1
        if self.call_count == 1:
            message = SimpleNamespace(
                content=None,
                tool_calls=[SimulationToolCall()],
            )
        else:
            message = SimpleNamespace(
                content=(
                    '{"reponse": "Il faudrait analyser les ventes.", '
                    '"questions_suggerees": []}'
                ),
                tool_calls=None,
            )
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class SimulationTools:
    def get_tool(self, tool_name, arguments):
        assert tool_name == "simuler_ca"
        assert arguments == {"variation_prix": 10, "variation_quantite": 0}
        return {
            "ca_actuel": 28478630.74,
            "variation_prix": 10,
            "variation_quantite": 0,
            "ca_projete": 31326493.81,
            "difference": 2847863.07,
            "variation_totale": 10,
        }


def test_simulation_tool_defaults_are_documented():
    definition = next(
        item
        for item in TOOL_DEFINITIONS
        if item["function"]["name"] == "simuler_ca"
    )
    properties = definition["function"]["parameters"]["properties"]

    assert "Utiliser 0" in properties["variation_prix"]["description"]
    assert "Utiliser 0" in properties["variation_quantite"]["description"]


def test_simulation_response_uses_the_calculated_values():
    agent = ExcelAgent.__new__(ExcelAgent)
    agent.model = "modele-de-test"
    agent.client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimulationCompletions())
    )
    agent.tools = SimulationTools()

    result = agent.ask_with_details(
        "Qu'est-ce qui se passe si j'augmente le prix de 10 % ?",
        history=[],
    )

    assert result["outil"] == "simuler_ca"
    assert "31 326 493,81 DH" in result["reponse"]
    assert "2 847 863,07 DH" in result["reponse"]
    assert "quantité vendue inchangée" in result["reponse"]
    assert "Il faudrait analyser" not in result["reponse"]
