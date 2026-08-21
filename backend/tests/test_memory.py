import memory


def test_session_is_saved_and_loaded_by_excel_file(isolated_database):
    session = memory.create_session("ventes.xlsx")
    session["exchanges"] = [
        {
            "question": "Quel est le chiffre d'affaires ?",
            "reponse": "17 500 DH",
            "outil": "chiffre_affaires_total",
        }
    ]

    memory.save_session("ventes.xlsx", session)

    sessions = memory.get_file_sessions("ventes.xlsx")
    assert len(sessions) == 1
    assert sessions[0]["session_id"] == session["session_id"]
    assert sessions[0]["title"] == "Quel est le chiffre d'affaires ?"
    assert memory.get_file_sessions("autre.xlsx") == []


def test_alert_of_same_type_is_replaced(isolated_database):
    memory.save_alert({"type": "baisse_ca_mensuel", "seuil": 10})
    memory.save_alert({"type": "baisse_ca_mensuel", "seuil": 20})

    alerts = memory.get_alerts()
    assert len(alerts) == 1
    assert alerts[0]["seuil"] == 20

    memory.delete_alert(alerts[0]["alert_id"])
    assert memory.get_alerts() == []
