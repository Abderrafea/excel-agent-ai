import streamlit as st

from memory import create_session, get_file_sessions, save_session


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


def show_details(exchange):
    with st.expander("Details techniques"):
        st.write("Outil utilise :", exchange["outil"])
        st.write("Donnees brutes :")
        st.write(exchange["donnees_brutes"])


def show_response(exchange):
    st.markdown(exchange["reponse"])
    show_details(exchange)


def main():
    init_state()

    st.title("Agent IA pour Excel")
    st.caption("Importez un fichier Excel, puis posez une question.")

    with st.sidebar:
        st.header("Session")

        uploaded_file = st.file_uploader(
            "Importer un fichier Excel",
            type=["xlsx", "xls"]
        )

        if uploaded_file is not None:
            if uploaded_file.name != st.session_state.excel_file_name:
                session = load_latest_session(uploaded_file.name)
                st.session_state.current_session = session
                st.session_state.history = session.get("exchanges", [])

            st.session_state.excel_file = uploaded_file
            st.session_state.excel_file_name = uploaded_file.name

        if st.session_state.excel_file_name:
            st.write("Fichier analyse :", st.session_state.excel_file_name)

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
        else:
            st.warning("Aucun fichier Excel importe.")

        if st.session_state.excel_file_name and st.button("Nouvelle session"):
            st.session_state.current_session = create_session(st.session_state.excel_file_name)
            st.session_state.history = []
            st.rerun()

        if st.button("Retirer le fichier"):
            st.session_state.excel_file = None
            st.session_state.excel_file_name = None
            st.session_state.current_session = None
            st.session_state.history = []
            st.rerun()

    if st.session_state.excel_file is None:
        st.info("Veuillez importer un fichier Excel depuis la barre laterale avant de poser une question.")
        return

    with st.form("question_form", clear_on_submit=True):
        question = st.text_input(
            "Votre question",
            placeholder="Exemple : Quel est le chiffre d'affaires total ?"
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
