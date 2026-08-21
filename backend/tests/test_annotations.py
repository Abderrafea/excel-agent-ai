import pandas as pd
from types import SimpleNamespace

import database
import memory
from agent import ExcelAgent, TOOL_DEFINITIONS
from tools import ExcelTools


def create_annotation_excel_file(tmp_path):
    path = tmp_path / "ventes_2026.xlsx"
    pd.DataFrame([
        {
            "Date": "2026-03-10",
            "Client": "Client A",
            "Chiffre_Affaires": 1000,
        },
        {
            "Date": "2026-04-10",
            "Client": "Client B",
            "Chiffre_Affaires": 1500,
        },
    ]).to_excel(path, index=False)
    return path


class GetAnnotationToolCall:
    id = "get-annotation-call"
    function = SimpleNamespace(
        name="get_annotations",
        arguments='{"target_label": "mars"}',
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


class AnnotationCompletions:
    def __init__(self):
        self.call_count = 0

    def create(self, **kwargs):
        self.call_count += 1
        if self.call_count == 1:
            message = SimpleNamespace(
                content=None,
                tool_calls=[GetAnnotationToolCall()],
            )
        else:
            message = SimpleNamespace(
                content=(
                    '{"reponse_naturelle": "Une campagne marketing est notee '
                    'pour mars.", "questions_suggerees": []}'
                ),
                tool_calls=None,
            )
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class AnnotationTools:
    def get_tool(self, tool_name, arguments):
        assert tool_name == "get_annotations"
        assert arguments == {"target_label": "mars"}
        return {
            "status": "found",
            "count": 1,
            "annotations": [{"comment": "campagne marketing"}],
        }


def test_annotation_is_saved_for_its_excel_file(isolated_database):
    saved = memory.save_annotation({
        "file_name": "ventes.xlsx",
        "target_type": "data_point",
        "target": {"mois": "2026-03"},
        "comment": "Campagne marketing ce mois-la.",
    })

    annotations = memory.get_annotations("ventes.xlsx")
    assert annotations == [saved]
    assert memory.get_annotations("autre.xlsx") == []


def test_annotation_can_be_deleted(isolated_database):
    saved = memory.save_annotation({
        "file_name": "ventes.xlsx",
        "target_type": "chart",
        "target": {"chart_type": "ligne"},
        "comment": "Rupture de stock.",
    })

    memory.delete_annotation(saved["annotation_id"])

    assert memory.get_annotations("ventes.xlsx") == []


def test_annotation_tools_are_exposed_to_the_llm():
    tool_names = {
        item["function"]["name"]
        for item in TOOL_DEFINITIONS
    }

    assert {
        "create_annotation",
        "get_annotations",
        "delete_annotation",
    } <= tool_names


def test_agent_accepts_natural_response_key_for_annotations():
    agent = ExcelAgent.__new__(ExcelAgent)
    agent.model = "modele-de-test"
    agent.client = SimpleNamespace(
        chat=SimpleNamespace(completions=AnnotationCompletions())
    )
    agent.tools = AnnotationTools()

    result = agent.ask_with_details(
        "Quelles annotations sont associees a mars ?",
        history=[],
    )

    assert result["outil"] == "get_annotations"
    assert result["reponse"] == "Une campagne marketing est notee pour mars."


def test_annotation_persists_between_tool_instances_and_database_restart(
    isolated_database,
    tmp_path,
):
    excel_path = create_annotation_excel_file(tmp_path)
    first_session_tools = ExcelTools(excel_path)

    created = first_session_tools.get_tool(
        "create_annotation",
        {
            "target_label": "mars",
            "comment": "campagne marketing",
            "target_type": "data_point",
        },
    )

    assert created["status"] == "created"
    assert created["annotation"]["target"]["label"] == "2026-03"

    database.reset_database_state()
    second_session_tools = ExcelTools(excel_path)
    found = second_session_tools.get_tool(
        "get_annotations",
        {"target_label": "mars"},
    )

    assert found["count"] == 1
    assert found["annotations"][0]["comment"] == "campagne marketing"

    deleted = second_session_tools.get_tool(
        "delete_annotation",
        {
            "target_label": "mars",
            "comment": "campagne marketing",
        },
    )

    assert deleted["status"] == "deleted"
    assert second_session_tools.get_tool(
        "get_annotations",
        {"target_label": "mars"},
    )["count"] == 0
