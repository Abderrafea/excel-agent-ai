import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import memory


def configure_test_memory(monkeypatch, tmp_path):
    monkeypatch.setattr(memory, "MEMORY_DIR", tmp_path)
    monkeypatch.setattr(
        memory,
        "MEMORY_FILE",
        tmp_path / "conversation_history.json",
    )


def test_annotation_is_saved_for_its_excel_file(monkeypatch, tmp_path):
    configure_test_memory(monkeypatch, tmp_path)

    saved = memory.save_annotation({
        "file_name": "ventes.xlsx",
        "target_type": "data_point",
        "target": {"mois": "2026-03"},
        "comment": "Campagne marketing ce mois-la.",
    })

    annotations = memory.get_annotations("ventes.xlsx")
    assert annotations == [saved]
    assert memory.get_annotations("autre.xlsx") == []


def test_annotation_can_be_deleted(monkeypatch, tmp_path):
    configure_test_memory(monkeypatch, tmp_path)
    saved = memory.save_annotation({
        "file_name": "ventes.xlsx",
        "target_type": "chart",
        "target": {"chart_type": "ligne"},
        "comment": "Rupture de stock.",
    })

    memory.delete_annotation(saved["annotation_id"])

    assert memory.get_annotations("ventes.xlsx") == []
