from pathlib import Path

import streamlit as st


st.set_page_config(
    page_title="Agent IA pour Excel",
    layout="centered"
)


def load_agent(excel_file):
    from agent import ExcelAgent

    return ExcelAgent(excel_file)


def init_state():
    if "history" not in st.session_state:
        st.session_state.history = []
    if "excel_file" not in st.session_state:
        st.session_state.excel_file = None
    if "excel_file_name" not in st.session_state:
        st.session_state.excel_file_name = None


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
                st.session_state.history = []
            st.session_state.excel_file = uploaded_file
            st.session_state.excel_file_name = uploaded_file.name

        if st.session_state.excel_file_name:
            st.write("Fichier :", st.session_state.excel_file_name)
        else:
            st.warning("Aucun fichier Excel importe.")

        st.write("Echanges :", len(st.session_state.history))

        if st.button("Retirer le fichier"):
            st.session_state.excel_file = None
            st.session_state.excel_file_name = None
            st.session_state.history = []
            st.rerun()

        if st.button("Vider l'historique"):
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
                    exchange = agent.ask_with_details(question)
                    st.session_state.history.append(exchange)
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
        show_response(st.session_state.history[-1])

        previous_exchanges = list(reversed(st.session_state.history[:-1]))
        if previous_exchanges:
            st.subheader("Reponses precedentes")
            for exchange in previous_exchanges:
                with st.expander(exchange["question"]):
                    show_response(exchange)
    else:
        st.info("Aucun echange pour le moment.")


if __name__ == "__main__":
    main()
