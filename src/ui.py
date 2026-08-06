import os

import streamlit as st
import pandas as pd

from alerts import evaluate_alerts
from chart_data import extract_chart_data
from file_store import file_hash, list_excel_files, save_uploaded_files
from memory import (
    create_session,
    delete_alert,
    delete_annotation,
    get_alerts,
    get_annotations,
    get_file_sessions,
    save_alert,
    save_annotation,
    save_session,
)
from shared_reports import (
    create_shared_report,
    get_shared_report,
    list_shared_reports,
    report_is_available,
    revoke_shared_report,
)
from tools import ExcelTools


st.set_page_config(
    page_title="Agent IA pour Excel",
    layout="centered"
)


def load_agent(excel_file, risk_files=None):
    from agent import ExcelAgent

    if hasattr(excel_file, "seek"):
        excel_file.seek(0)

    return ExcelAgent(excel_file, risk_files=risk_files)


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


def risk_analysis_from_history(history, default_file_name):
    for exchange in history:
        used_tools = exchange.get("outil")
        uses_risk_tool = (
            "clients_a_risque" in used_tools
            if isinstance(used_tools, list)
            else used_tools == "clients_a_risque"
        )
        if uses_risk_tool:
            return {
                "exchange": exchange,
                "file_names": exchange.get(
                    "fichiers_risque",
                    [default_file_name],
                ),
            }
    return None


def select_session(file_name, session_id):
    sessions = get_file_sessions(file_name)

    for session in sessions:
        if session.get("session_id") == session_id:
            st.session_state.current_session = session
            st.session_state.history = session.get("exchanges", [])
            st.session_state.risk_analysis = risk_analysis_from_history(
                st.session_state.history,
                file_name,
            )
            if st.session_state.risk_analysis:
                st.session_state.risk_file_names = st.session_state.risk_analysis[
                    "file_names"
                ]
            reset_chart_state()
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
    if "chart_type" not in st.session_state:
        st.session_state.chart_type = None
    if "chart_exchange" not in st.session_state:
        st.session_state.chart_exchange = None
    if "chart_revision" not in st.session_state:
        st.session_state.chart_revision = 0
    if "recent_import_alerts" not in st.session_state:
        st.session_state.recent_import_alerts = {}
    if "simulation_result" not in st.session_state:
        st.session_state.simulation_result = None
    if "last_shared_report_id" not in st.session_state:
        st.session_state.last_shared_report_id = None
    if "risk_file_names" not in st.session_state:
        st.session_state.risk_file_names = []
    if "risk_analysis" not in st.session_state:
        st.session_state.risk_analysis = None


def reset_chart_state():
    st.session_state.chart_type = None
    st.session_state.chart_exchange = None
    st.session_state.chart_revision = st.session_state.get("chart_revision", 0) + 1


def activate_file(excel_path):
    if excel_path.name != st.session_state.excel_file_name:
        if st.session_state.excel_file_name is not None:
            st.session_state.recent_import_alerts = {}
        session = load_latest_session(excel_path.name)
        st.session_state.current_session = session
        st.session_state.history = session.get("exchanges", [])
        st.session_state.comparison_result = None
        st.session_state.simulation_result = None
        st.session_state.last_shared_report_id = None
        st.session_state.risk_file_names = [excel_path.name]
        st.session_state.risk_analysis = risk_analysis_from_history(
            st.session_state.history,
            excel_path.name,
        )
        if st.session_state.risk_analysis:
            st.session_state.risk_file_names = st.session_state.risk_analysis[
                "file_names"
            ]
        reset_chart_state()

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


def show_chart(exchange, chart_type):
    chart_data = extract_chart_data(exchange)
    if chart_data is None:
        return
    raw, label_field, value_field = chart_data
    frame = pd.DataFrame(raw).set_index(label_field)[[value_field]]
    if chart_type == "ligne":
        st.line_chart(frame)
    elif chart_type == "barres":
        st.bar_chart(frame)
    elif chart_type == "histogramme":
        histogram_data = frame.reset_index()
        st.vega_lite_chart(histogram_data, {
            "mark": {"type": "bar", "tooltip": True},
            "encoding": {
                "x": {
                    "field": value_field,
                    "type": "quantitative",
                    "bin": True,
                },
                "y": {"aggregate": "count", "type": "quantitative"},
            },
        })
    else:
        pie_data = frame.reset_index()
        st.vega_lite_chart(pie_data, {"mark": {"type": "arc", "tooltip": True}, "encoding": {"theta": {"field": value_field, "type": "quantitative"}, "color": {"field": label_field, "type": "nominal"}}})


def annotation_target_label(annotation):
    target = annotation.get("target", {})
    target_type = annotation.get("target_type")
    if target_type == "data_point":
        return (
            f"Donnee : {target.get('label', '')} | "
            f"{target.get('value_field', '')} = {target.get('value', '')}"
        )
    if target_type == "chart":
        return f"Graphique : {target.get('chart_type', '')}"
    return f"Reponse : {target.get('question', '')}"


def show_annotations_ui(file_name, exchange, chart_source, chart_type):
    with st.expander("Annotations et commentaires"):
        chart_data = extract_chart_data(chart_source)
        target_options = ["Derniere reponse"]
        if chart_data:
            target_options.append("Point de donnees")
        if chart_data and chart_type != "Aucun graphique":
            target_options.append("Graphique affiche")

        selected_target = st.selectbox(
            "Ajouter une note sur",
            target_options,
        )

        if selected_target == "Point de donnees":
            rows, label_field, value_field = chart_data
            point_index = st.selectbox(
                "Donnee concernee",
                range(len(rows)),
                format_func=lambda index: (
                    f"{rows[index][label_field]} - "
                    f"{rows[index][value_field]}"
                ),
            )
            selected_row = rows[point_index]
            target_type = "data_point"
            target = {
                "label_field": label_field,
                "label": selected_row[label_field],
                "value_field": value_field,
                "value": selected_row[value_field],
                "source_question": chart_source.get("question", ""),
            }
        elif selected_target == "Graphique affiche":
            target_type = "chart"
            target = {
                "chart_type": chart_type,
                "source_question": chart_source.get("question", ""),
                "outil": chart_source.get("outil"),
            }
        else:
            target_type = "response"
            target = {
                "question": exchange.get("question", ""),
                "outil": exchange.get("outil"),
            }

        with st.form("annotation_form", clear_on_submit=True):
            comment = st.text_area(
                "Commentaire",
                placeholder="Exemple : campagne marketing ce mois-la",
            )
            submitted = st.form_submit_button("Enregistrer la note")

        if submitted:
            if not comment.strip():
                st.warning("Veuillez saisir un commentaire.")
            else:
                save_annotation({
                    "file_name": file_name,
                    "target_type": target_type,
                    "target": target,
                    "comment": comment.strip(),
                })
                st.success("Annotation enregistree.")

        annotations = get_annotations(file_name)
        if annotations:
            st.markdown("**Notes enregistrees**")
        for annotation in annotations:
            with st.container(border=True):
                st.caption(
                    f"{annotation_target_label(annotation)} | "
                    f"{annotation.get('created_at', '')}"
                )
                st.write(annotation.get("comment", ""))
                if st.button(
                    "Supprimer",
                    key=f"delete_annotation_{annotation['annotation_id']}",
                ):
                    delete_annotation(annotation["annotation_id"])
                    st.rerun()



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


def show_alert_evaluation(file_name, evaluation):
    st.markdown(f"**{file_name}**")
    if evaluation["error"]:
        st.info(f"Controle impossible : {evaluation['error']}")
        return

    if not evaluation["alerts"]:
        st.success("Aucune baisse ne depasse le seuil configure.")
        return

    for alert in evaluation["alerts"]:
        st.warning(
            f"Baisse de {alert['baisse_pourcentage']:.2f}% entre "
            f"{alert['mois_precedent']} ({alert['ca_precedent']:,.0f} DH) "
            f"et {alert['mois_actuel']} ({alert['ca_actuel']:,.0f} DH). "
            f"Seuil : {alert['seuil']:.2f}%."
        )


def show_simulation(result):
    if isinstance(result, str):
        st.error(result)
        return

    ca_actuel = result["ca_actuel"]
    ca_projete = result["ca_projete"]
    difference = result["difference"]
    variation_totale = result["variation_totale"]

    st.subheader("Resultat de la simulation")
    current_column, projected_column = st.columns(2)
    with current_column:
        st.metric("CA actuel", f"{ca_actuel:,.2f} DH")
    with projected_column:
        st.metric(
            "CA projete",
            f"{ca_projete:,.2f} DH",
            f"{difference:+,.2f} DH",
        )

    if difference > 0:
        st.success(
            f"Le chiffre d'affaires augmenterait de {difference:,.2f} DH, "
            f"soit {variation_totale:.2f} %."
        )
    elif difference < 0:
        st.warning(
            f"Le chiffre d'affaires diminuerait de {abs(difference):,.2f} DH, "
            f"soit {abs(variation_totale):.2f} %."
        )
    else:
        st.info("Le chiffre d'affaires projete reste identique au CA actuel.")


def show_simulator(excel_file):
    with st.expander("Simulateur what-if"):
        st.caption(
            "La simulation applique les variations a toutes les ventes du fichier."
        )
        with st.form("simulation_form"):
            price_column, quantity_column = st.columns(2)
            with price_column:
                variation_prix = st.slider(
                    "Variation du prix (%)",
                    min_value=-100,
                    max_value=100,
                    value=0,
                    step=1,
                )
            with quantity_column:
                variation_quantite = st.slider(
                    "Variation de la quantite vendue (%)",
                    min_value=-100,
                    max_value=100,
                    value=0,
                    step=1,
                )
            submitted = st.form_submit_button(
                "Calculer le CA projete",
                use_container_width=True,
            )

        if submitted:
            st.session_state.simulation_result = ExcelTools(
                excel_file
            ).simuler_ca(
                variation_prix=variation_prix,
                variation_quantite=variation_quantite,
            )

        if st.session_state.simulation_result is not None:
            show_simulation(st.session_state.simulation_result)


def selected_risk_files(stored_files):
    selected_names = set(st.session_state.get("risk_file_names", []))
    selected = [path for path in stored_files if path.name in selected_names]
    return selected or [st.session_state.excel_file]


def extract_risk_result(exchange):
    raw_data = exchange.get("donnees_brutes") if exchange else None
    if isinstance(raw_data, dict) and "clients" in raw_data:
        return raw_data
    if isinstance(raw_data, dict):
        candidate = raw_data.get("clients_a_risque")
        if isinstance(candidate, dict):
            return candidate
    return None


def exchange_uses_tool(exchange, tool_name):
    used_tools = exchange.get("outil") if exchange else None
    if isinstance(used_tools, list):
        return tool_name in used_tools
    return used_tools == tool_name


def store_exchange(exchange):
    if exchange_uses_tool(exchange, "clients_a_risque"):
        exchange["fichiers_risque"] = list(
            st.session_state.risk_file_names
        )

    st.session_state.history.insert(0, exchange)

    if extract_chart_data(exchange):
        st.session_state.chart_exchange = exchange
        st.session_state.chart_type = exchange.get("graphique")
        st.session_state.chart_revision += 1
    else:
        reset_chart_state()

    if exchange_uses_tool(exchange, "clients_a_risque"):
        st.session_state.risk_analysis = {
            "exchange": exchange,
            "file_names": list(st.session_state.risk_file_names),
        }

    st.session_state.current_session["exchanges"] = st.session_state.history
    save_session(
        st.session_state.excel_file_name,
        st.session_state.current_session,
    )


def show_risk_result(risk_analysis, show_explanation=True):
    if not risk_analysis:
        return

    exchange = risk_analysis.get("exchange", {})
    result = extract_risk_result(exchange)
    if result is None:
        return

    if show_explanation:
        st.markdown(exchange.get("reponse", ""))

    summary = result.get("resume", {})
    total_column, high_column, medium_column = st.columns(3)
    with total_column:
        st.metric("Clients analyses", result.get("nombre_clients", 0))
    with high_column:
        st.metric("Risque eleve", summary.get("eleve", 0))
    with medium_column:
        st.metric("Risque moyen", summary.get("moyen", 0))

    st.caption(
        f"Periodes comparees : {result.get('periode_precedente', '')} et "
        f"{result.get('periode_recente', '')} | "
        f"Nouveaux clients : {summary.get('nouveau', 0)}"
    )
    clients = result.get("clients", [])
    if not clients:
        st.success("Aucun client ne depasse le seuil de risque selectionne.")
        return

    table = pd.DataFrame(clients)[[
        "client",
        "score_risque",
        "niveau_risque",
        "baisse_ca_pourcentage",
        "baisse_commandes_pourcentage",
        "jours_sans_achat",
    ]].rename(columns={
        "client": "Client",
        "score_risque": "Score",
        "niveau_risque": "Niveau",
        "baisse_ca_pourcentage": "Baisse CA (%)",
        "baisse_commandes_pourcentage": "Baisse commandes (%)",
        "jours_sans_achat": "Jours sans achat",
    })
    st.dataframe(table, use_container_width=True, hide_index=True)
    chart = table.set_index("Client")[["Score"]]
    st.bar_chart(chart)


def show_risk_analysis(stored_files):
    available_names = [path.name for path in stored_files]
    selected_names = [
        name
        for name in st.session_state.risk_file_names
        if name in available_names
    ]
    if not selected_names and st.session_state.excel_file_name:
        selected_names = [st.session_state.excel_file_name]
        st.session_state.risk_file_names = selected_names

    with st.expander("Clients a risque"):
        with st.form("risk_analysis_form"):
            st.multiselect(
                "Fichiers et periodes a analyser",
                available_names,
                key="risk_file_names",
            )
            threshold_column, limit_column = st.columns(2)
            with threshold_column:
                minimum_score = st.slider(
                    "Score minimum",
                    min_value=0,
                    max_value=100,
                    value=30,
                    step=5,
                )
            with limit_column:
                limit = st.number_input(
                    "Nombre maximum de clients",
                    min_value=1,
                    max_value=100,
                    value=10,
                    step=1,
                )
            submitted = st.form_submit_button(
                "Analyser les risques avec l'IA",
                use_container_width=True,
            )

        if submitted:
            risk_files = selected_risk_files(stored_files)
            if not st.session_state.risk_file_names:
                st.warning("Selectionnez au moins un fichier.")
            else:
                with st.spinner("Analyse des risques avec GroqCloud..."):
                    try:
                        agent = load_agent(
                            st.session_state.excel_file,
                            risk_files=risk_files,
                        )
                        exchange = agent.ask_with_details(
                            (
                                "Utilise clients_a_risque avec un score minimum "
                                f"de {minimum_score} et une limite de {limit}. "
                                "Explique dans un paragraphe distinct pourquoi "
                                "chaque client retourne est a risque."
                            ),
                            history=st.session_state.history[:5],
                        )
                        if not exchange_uses_tool(
                            exchange,
                            "clients_a_risque",
                        ):
                            st.error(
                                "Le modele n'a pas selectionne l'outil d'analyse des risques."
                            )
                        elif extract_risk_result(exchange) is None:
                            st.error(str(exchange.get("donnees_brutes")))
                        else:
                            store_exchange(exchange)
                            st.rerun()
                    except Exception as error:
                        st.error("Impossible d'analyser les clients a risque.")
                        st.write(str(error))

        show_risk_result(
            st.session_state.risk_analysis,
            show_explanation=False,
        )


def build_share_link(report_id):
    base_url = os.getenv(
        "APP_BASE_URL",
        "http://localhost:8501",
    ).rstrip("/")
    return f"{base_url}/?rapport={report_id}"


def show_read_only_annotations(annotations):
    if not annotations:
        return

    st.subheader("Annotations et commentaires")
    for annotation in annotations:
        st.markdown(f"**{annotation_target_label(annotation)}**")
        st.write(annotation.get("comment", ""))
        st.caption(annotation.get("created_at", ""))


def show_shared_report_page(report_id):
    report = get_shared_report(report_id)
    if report is None:
        st.title("Rapport indisponible")
        st.error(
            "Ce lien est incorrect, expire ou a ete desactive par son auteur."
        )
        return

    st.title(report.get("title", "Rapport d'analyse Excel"))
    st.caption(
        f"Fichier analyse : {report.get('file_name', '')} | "
        f"Rapport cree le {report.get('created_at', '')} | "
        f"Valide jusqu'au {report.get('expires_at', '')}"
    )
    st.info("Rapport partage en lecture seule.")

    comparison = report.get("comparison")
    if comparison is not None:
        show_comparison(comparison)
        st.divider()

    simulation = report.get("simulation")
    if simulation is not None:
        show_simulation(simulation)
        st.divider()

    alert_evaluation = report.get("alerts")
    if alert_evaluation is not None:
        st.subheader("Alertes")
        show_alert_evaluation(
            report.get("file_name", "Fichier analyse"),
            alert_evaluation,
        )
        st.divider()

    risk_analysis = report.get("risk_analysis")
    if risk_analysis:
        st.subheader("Clients a risque")
        show_risk_result(risk_analysis)
        st.divider()

    displayed_chart = report.get("displayed_chart")
    displayed_chart_question = None
    if displayed_chart:
        displayed_chart_question = displayed_chart.get(
            "exchange",
            {},
        ).get("question")
        st.subheader("Graphique")
        show_chart(
            displayed_chart.get("exchange", {}),
            displayed_chart.get("chart_type"),
        )
        st.divider()

    st.subheader("Analyses")
    for exchange in reversed(report.get("exchanges", [])):
        if risk_analysis and exchange_uses_tool(
            exchange,
            "clients_a_risque",
        ):
            continue
        st.markdown(f"#### {exchange.get('question', 'Question')}")
        st.markdown(exchange.get("reponse", ""))
        chart_type = exchange.get("graphique")
        if (
            chart_type
            and exchange.get("question") != displayed_chart_question
            and extract_chart_data(exchange)
        ):
            show_chart(exchange, chart_type)

    show_read_only_annotations(report.get("annotations", []))


def show_share_ui(file_name, session, alert_evaluation, displayed_chart):
    with st.expander("Partager le rapport"):
        validity_days = st.number_input(
            "Duree de validite du lien (jours)",
            min_value=1,
            max_value=365,
            value=30,
            step=1,
        )
        if st.button(
            "Generer un lien en lecture seule",
            use_container_width=True,
        ):
            report = create_shared_report(
                file_name=file_name,
                title=session.get("title") or "Rapport d'analyse Excel",
                exchanges=st.session_state.history,
                annotations=get_annotations(file_name),
                comparison=st.session_state.comparison_result,
                simulation=st.session_state.simulation_result,
                alerts=alert_evaluation,
                risk_analysis=st.session_state.risk_analysis,
                displayed_chart=displayed_chart,
                validity_days=validity_days,
            )
            st.session_state.last_shared_report_id = report["report_id"]

        if st.session_state.last_shared_report_id:
            share_link = build_share_link(
                st.session_state.last_shared_report_id
            )
            st.success("Le lien de lecture seule est pret.")
            st.code(share_link, language=None)
            st.markdown(f"[Ouvrir le rapport partage]({share_link})")

        reports = list_shared_reports(file_name)
        if reports:
            st.markdown("**Liens deja generes**")

        for report in reports:
            link = build_share_link(report["report_id"])
            if report_is_available(report):
                link_column, action_column = st.columns([3, 1])
                with link_column:
                    st.markdown(
                        f"[Cree le {report['created_at']}]({link})"
                    )
                    st.caption(f"Expiration : {report['expires_at']}")
                with action_column:
                    if st.button(
                        "Desactiver",
                        key=f"revoke_report_{report['report_id']}",
                    ):
                        revoke_shared_report(report["report_id"])
                        if (
                            st.session_state.last_shared_report_id
                            == report["report_id"]
                        ):
                            st.session_state.last_shared_report_id = None
                        st.rerun()
            else:
                status = "Desactive" if not report.get("active") else "Expire"
                st.caption(
                    f"{status} | cree le {report.get('created_at', '')}"
                )

def main():
    report_id = st.query_params.get("rapport")
    if report_id:
        show_shared_report_page(report_id)
        return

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
                import_results = save_uploaded_files(
                    uploaded_files
                )
                st.session_state.import_feedback = import_results
                rules = get_alerts()
                st.session_state.recent_import_alerts = {
                    result["path"].name: evaluate_alerts(
                        result["path"],
                        rules,
                    )
                    for result in import_results
                    if result["status"] == "saved" and rules
                }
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
                current_rule = next(
                    (
                        rule
                        for rule in get_alerts()
                        if rule.get("type") == "baisse_ca_mensuel"
                    ),
                    None,
                )
                default_threshold = (
                    float(current_rule["seuil"])
                    if current_rule
                    else 10.0
                )
                threshold = st.number_input(
                    "Seuil de baisse mensuelle (%)",
                    min_value=1.0,
                    max_value=100.0,
                    value=default_threshold,
                    step=1.0,
                )
                if st.button("Enregistrer le seuil"):
                    save_alert({
                        "type": "baisse_ca_mensuel",
                        "seuil": threshold,
                    })
                    st.session_state.recent_import_alerts = {}
                    st.rerun()
                if current_rule:
                    st.caption(
                        f"Seuil actif : {current_rule['seuil']}%"
                    )
                    if st.button("Supprimer le seuil"):
                        delete_alert(current_rule["alert_id"])
                        st.session_state.recent_import_alerts = {}
                        st.rerun()
        else:
            st.warning("Aucun fichier Excel conserve.")

        if st.session_state.excel_file_name and st.button("Nouvelle session"):
            st.session_state.current_session = create_session(st.session_state.excel_file_name)
            st.session_state.history = []
            st.session_state.risk_analysis = None
            reset_chart_state()
            st.rerun()

    if st.session_state.excel_file is None:
        st.info("Veuillez importer un fichier Excel depuis la barre laterale avant de poser une question.")
        return

    if st.session_state.get("comparison_result") is not None:
        show_comparison(st.session_state.comparison_result)
        st.divider()

    rules = get_alerts()
    active_alert_evaluation = None
    if rules:
        st.subheader("Alertes automatiques")
        recent_alerts = st.session_state.recent_import_alerts
        for file_name, evaluation in recent_alerts.items():
            show_alert_evaluation(file_name, evaluation)

        if st.session_state.excel_file_name in recent_alerts:
            active_alert_evaluation = recent_alerts[
                st.session_state.excel_file_name
            ]
        else:
            active_alert_evaluation = evaluate_alerts(
                st.session_state.excel_file,
                rules,
            )
            show_alert_evaluation(
                st.session_state.excel_file_name,
                active_alert_evaluation,
            )
        st.divider()

    show_risk_analysis(stored_files)
    st.divider()

    show_simulator(st.session_state.excel_file)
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
                    agent = load_agent(
                        st.session_state.excel_file,
                        risk_files=selected_risk_files(stored_files),
                    )
                    exchange = agent.ask_with_details(
                        question,
                        history=st.session_state.history[:5]
                    )
                    store_exchange(exchange)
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

        chart_source = st.session_state.chart_exchange
        chart_choice = "Aucun graphique"
        if chart_source and extract_chart_data(chart_source):
            chart_options = [
                "Aucun graphique",
                "barres",
                "ligne",
                "camembert",
                "histogramme",
            ]
            selected_type = st.session_state.chart_type
            chart_choice = st.selectbox(
                "Afficher les donnees en",
                chart_options,
                index=(
                    chart_options.index(selected_type)
                    if selected_type in chart_options
                    else 0
                ),
                key=f"chart_selector_{st.session_state.chart_revision}",
            )
            if chart_choice != "Aucun graphique":
                show_chart(chart_source, chart_choice)

        if chart_source and chart_choice != "Aucun graphique":
            show_annotations_ui(
                st.session_state.excel_file_name,
                st.session_state.history[0],
                chart_source,
                chart_choice,
            )

        displayed_chart = None
        if chart_source and chart_choice != "Aucun graphique":
            displayed_chart = {
                "exchange": chart_source,
                "chart_type": chart_choice,
            }

        previous_exchanges = st.session_state.history[1:]
        if previous_exchanges:
            st.subheader("Reponses precedentes")
            for exchange in previous_exchanges:
                with st.expander(exchange["question"]):
                    show_response(exchange)

        show_share_ui(
            st.session_state.excel_file_name,
            st.session_state.current_session,
            active_alert_evaluation,
            displayed_chart,
        )
    else:
        st.info("Aucun echange pour le moment.")


if __name__ == "__main__":
    main()
