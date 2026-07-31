import streamlit as st
import pandas as pd

from file_store import file_hash, list_excel_files, save_uploaded_files
from memory import create_session, delete_alert, get_alerts, get_file_sessions, save_alert, save_session


st.set_page_config(
    page_title="Agent IA pour Excel",
    layout="centered"
)


def load_agent(excel_file):
    from agent import ExcelAgent

    if hasattr(excel_file, "seek"):
        excel_file.seek(0)

    return ExcelAgent(excel_file)


def load_latest_session(file_name):
    sessions = get_file_sessions(file_name)

    if sessions:
        return sessions[0]

    return create_session(file_name)


def session_label(session):
    exchanges = session.get("exchanges", [])
    exchanges_count = len(exchanges)
    title = session.get("title")

    if not title and exchanges:
        title = exchanges[-1].get("question")

    if not title:
        title = "Session sans question"

    updated_at = session.get("updated_at", "")
    return f"{title} | {exchanges_count} echange(s) | maj {updated_at}"


def select_session(file_name, session_id):
    sessions = get_file_sessions(file_name)

    for session in sessions:
        if session.get("session_id") == session_id:
            st.session_state.current_session = session
            st.session_state.history = session.get("exchanges", [])
            return


def init_state():
    if "history" not in st.session_state:
        st.session_state.history = []
    if "excel_file" not in st.session_state:
        st.session_state.excel_file = None
    if "excel_file_name" not in st.session_state:
        st.session_state.excel_file_name = None
    if "current_session" not in st.session_state:
        st.session_state.current_session = None
    if "comparison_result" not in st.session_state:
        st.session_state.comparison_result = None
    if "import_feedback" not in st.session_state:
        st.session_state.import_feedback = []
    if "processed_upload_batch" not in st.session_state:
        st.session_state.processed_upload_batch = None


def activate_file(excel_path):
    if excel_path.name != st.session_state.excel_file_name:
        session = load_latest_session(excel_path.name)
        st.session_state.current_session = session
        st.session_state.history = session.get("exchanges", [])
        st.session_state.comparison_result = None

    st.session_state.excel_file = excel_path
    st.session_state.excel_file_name = excel_path.name


def show_import_feedback():
    for result in st.session_state.import_feedback:
        if result["status"] == "saved":
            st.success(f"{result['path'].name} a ete enregistre.")
        elif result["status"] == "duplicate":
            st.info(
                f"{result['original_name']} existe deja sous le nom "
                f"{result['path'].name}."
            )
        else:
            st.error(
                f"{result['original_name']} : {result['error']}"
            )


def show_details(exchange):
    with st.expander("Details techniques"):
        st.write("Outil utilise :", exchange["outil"])
        st.write("Donnees brutes :")
        st.write(exchange["donnees_brutes"])


def show_response(exchange):
    st.markdown(exchange["reponse"])
    show_details(exchange)




def set_suggested_question(question):
    st.session_state.question_input = question


def show_suggestions(exchange):
    suggestions = exchange.get("questions_suggerees", [])
    if not suggestions:
        return
    st.caption("Questions suggerees")
    columns = st.columns(len(suggestions))
    for index, suggestion in enumerate(suggestions):
        with columns[index]:
            st.button(
                suggestion,
                key=f"suggestion_{index}",
                on_click=set_suggested_question,
                args=(suggestion,),
                use_container_width=True
            )


def detect_chart_type(question):
    text = question.lower()
    if "camembert" in text or "secteur" in text: return "camembert"
    if "ligne" in text or "courbe" in text: return "ligne"
    if "graphique" in text or "barre" in text: return "barres"
    return None

def show_chart(exchange, chart_type):
    raw = exchange.get("donnees_brutes")
    if not isinstance(raw, list) or not raw or not isinstance(raw[0], dict): return
    if {"mois", "chiffre_affaires"}.issubset(raw[0]):
        label_field = "mois"
    elif {"client", "chiffre_affaires"}.issubset(raw[0]):
        label_field = "client"
    elif {"produit", "quantite_vendue"}.issubset(raw[0]):
        label_field = "produit"
    else: return
    value_field = "chiffre_affaires" if "chiffre_affaires" in raw[0] else "quantite_vendue"
    frame = pd.DataFrame(raw).set_index(label_field)[[value_field]]
    if chart_type == "ligne": st.line_chart(frame)
    elif chart_type == "barres": st.bar_chart(frame)
    else:
        chart_data = frame.reset_index()
        st.vega_lite_chart(chart_data, {"mark": {"type": "arc", "tooltip": True}, "encoding": {"theta": {"field": value_field, "type": "quantitative"}, "color": {"field": label_field, "type": "nominal"}}})



def show_comparison(result):
    if isinstance(result, str):
        st.error(result)
        return
    ca_1 = result["chiffre_affaires_fichier_1"]
    ca_2 = result["chiffre_affaires_fichier_2"]
    difference = result["difference"]
    variation = result["variation_pourcentage"]
    st.subheader("Resultat de la comparaison")
    col1, col2 = st.columns(2)
    with col1: st.metric("Premier fichier", f"{ca_1:,.0f} DH")
    with col2: st.metric("Deuxieme fichier", f"{ca_2:,.0f} DH", f"{variation:+.2f}%")
    if difference > 0:
        st.success(f"Le chiffre d affaires du deuxieme fichier est superieur de {difference:,.0f} DH, soit une hausse de {variation:.2f}%.")
    elif difference < 0:
        st.warning(f"Le chiffre d affaires du deuxieme fichier est inferieur de {abs(difference):,.0f} DH, soit une baisse de {abs(variation):.2f}%.")
    else:
        st.info("Les deux fichiers ont le meme chiffre d affaires total.")
    with st.expander("Voir l evolution mensuelle"):
        col1, col2 = st.columns(2)
        with col1:
            st.write("Premier fichier")
            st.dataframe(pd.DataFrame(result["evolution_fichier_1"]))
        with col2:
            st.write("Deuxieme fichier")
            st.dataframe(pd.DataFrame(result["evolution_fichier_2"]))

def check_alerts(excel_file):
    messages = []
    result = load_agent(excel_file).tools.evolution_mensuelle()
    if isinstance(result, str): return messages
    for rule in get_alerts():
        for previous, current in zip(result, result[1:]):
            if previous["chiffre_affaires"] == 0: continue
            baisse = (previous["chiffre_affaires"] - current["chiffre_affaires"]) / previous["chiffre_affaires"] * 100
            if baisse >= rule["seuil"]: messages.append("Baisse mensuelle detectee : " + str(round(baisse, 1)) + "%")
    return messages

def main():
    init_state()

    st.title("Agent IA pour Excel")
    st.caption("Importez un fichier Excel, puis posez une question.")

    with st.sidebar:
        st.header("Fichiers Excel")

        uploaded_files = st.file_uploader(
            "Importer un ou plusieurs fichiers",
            type=["xlsx", "xls"],
            accept_multiple_files=True,
        )

        if uploaded_files:
            upload_batch = tuple(
                (uploaded_file.name, file_hash(uploaded_file.getvalue()))
                for uploaded_file in uploaded_files
            )
            if upload_batch != st.session_state.processed_upload_batch:
                st.session_state.import_feedback = save_uploaded_files(
                    uploaded_files
                )
                st.session_state.processed_upload_batch = upload_batch
                st.rerun()
        else:
            st.session_state.processed_upload_batch = None

        show_import_feedback()
        stored_files = list_excel_files()

        if stored_files:
            file_names = [path.name for path in stored_files]
            current_name = st.session_state.excel_file_name
            selected_name = st.selectbox(
                "Fichier a analyser",
                file_names,
                index=(
                    file_names.index(current_name)
                    if current_name in file_names
                    else 0
                ),
            )
            selected_file = next(
                path for path in stored_files if path.name == selected_name
            )
            activate_file(selected_file)
            st.caption(f"{len(stored_files)} fichier(s) conserve(s)")

            sessions = get_file_sessions(st.session_state.excel_file_name)
            session_ids = [session["session_id"] for session in sessions]
            current_session_id = None

            if st.session_state.current_session:
                current_session_id = st.session_state.current_session.get("session_id")

            if sessions:
                selected_session_id = st.selectbox(
                    "Sessions sauvegardees",
                    session_ids,
                    index=session_ids.index(current_session_id) if current_session_id in session_ids else 0,
                    format_func=lambda session_id: session_label(
                        next(session for session in sessions if session["session_id"] == session_id)
                    )
                )

                if selected_session_id != current_session_id:
                    select_session(st.session_state.excel_file_name, selected_session_id)
                    st.rerun()

            st.write("Echanges :", len(st.session_state.history))

            comparison_files = [
                path for path in stored_files if path.name != selected_name
            ]
            if comparison_files:
                comparison_name = st.selectbox(
                    "Comparer avec",
                    [path.name for path in comparison_files],
                )
                comparison_file = next(
                    path
                    for path in comparison_files
                    if path.name == comparison_name
                )
                if st.button(
                    "Comparer les deux fichiers",
                    use_container_width=True,
                ):
                    st.session_state.comparison_result = load_agent(
                        st.session_state.excel_file
                    ).tools.comparer_fichiers(comparison_file)

            with st.expander("Alertes personnalisees"):
                seuil = st.number_input("Seuil de baisse mensuelle (%)", 1.0, 100.0, 10.0)
                if st.button("Enregistrer l alerte"): save_alert({"type": "baisse_ca_mensuel", "seuil": seuil})
        else:
            st.warning("Aucun fichier Excel conserve.")

        if st.session_state.excel_file_name and st.button("Nouvelle session"):
            st.session_state.current_session = create_session(st.session_state.excel_file_name)
            st.session_state.history = []
            st.rerun()

    if st.session_state.excel_file is None:
        st.info("Veuillez importer un fichier Excel depuis la barre laterale avant de poser une question.")
        return

    if st.session_state.get("comparison_result") is not None:
        show_comparison(st.session_state.comparison_result)
        st.divider()

    with st.form("question_form", clear_on_submit=True):
        question = st.text_input(
            "Votre question",
            placeholder="Exemple : Quel est le chiffre d'affaires total ?",
            key="question_input"
        )
        submitted = st.form_submit_button("Envoyer")

    if submitted:
        question = question.strip()

        if not question:
            st.warning("Veuillez saisir une question.")
        else:
            with st.spinner("Analyse avec GroqCloud en cours..."):
                try:
                    agent = load_agent(st.session_state.excel_file)
                    exchange = agent.ask_with_details(
                        question,
                        history=st.session_state.history[:5]
                    )
                    st.session_state.history.insert(0, exchange)

                    st.session_state.current_session["exchanges"] = st.session_state.history
                    save_session(
                        st.session_state.excel_file_name,
                        st.session_state.current_session
                    )
                    st.rerun()
                except ModuleNotFoundError as e:
                    st.error(f"Dependance manquante : {e.name}")
                    st.info("Installez les dependances avec : pip install -r requirements.txt")
                except ValueError as e:
                    st.error("Configuration GroqCloud manquante.")
                    st.write(str(e))
                    st.info("Ajoutez GROQ_API_KEY dans le fichier .env, puis relancez l'application.")
                except Exception as e:
                    st.error("Erreur pendant l'appel a GroqCloud ou la lecture du fichier Excel.")
                    st.write(str(e))

    if st.session_state.history:
        show_response(st.session_state.history[0])
        show_suggestions(st.session_state.history[0])

        chart_choice = detect_chart_type(st.session_state.history[0]["question"])
        if chart_choice is None:
            chart_choice = st.selectbox("Afficher les donnees en", ["Aucun graphique", "barres", "ligne", "camembert"])
        if chart_choice != "Aucun graphique":
            show_chart(st.session_state.history[0], chart_choice)

        previous_exchanges = st.session_state.history[1:]
        if previous_exchanges:
            st.subheader("Reponses precedentes")
            for exchange in previous_exchanges:
                with st.expander(exchange["question"]):
                    show_response(exchange)
    else:
        st.info("Aucun echange pour le moment.")


if __name__ == "__main__":
    main()
