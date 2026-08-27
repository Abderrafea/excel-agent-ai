import os
from datetime import datetime
from pathlib import Path

from agent import ExcelAgent
from data_quality import sales_warnings
from file_store import IMPORT_DIR
from memory import create_session, get_session, save_session
from tools import ExcelTools


def import_directory():
    return Path(os.getenv("EXCEL_IMPORT_DIR", IMPORT_DIR)).resolve()


def resolve_excel_file(file_name):
    safe_name = Path(file_name).name
    if safe_name != file_name or not safe_name:
        raise ValueError("Nom de fichier Excel invalide.")

    directory = import_directory()
    path = (directory / safe_name).resolve()
    if path.parent != directory:
        raise ValueError("Chemin de fichier Excel invalide.")
    if not path.is_file():
        raise FileNotFoundError(f"Fichier Excel introuvable : {safe_name}")
    if path.suffix.lower() not in {".xlsx", ".xls"}:
        raise ValueError("Seuls les fichiers .xlsx et .xls sont acceptes.")
    return path


def excel_file_info(path):
    path = Path(path)
    stat = path.stat()
    return {
        "name": path.name,
        "size": stat.st_size,
        "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(
            timespec="seconds"
        ),
    }


def build_file_overview(excel_path):
    tools = ExcelTools(excel_path)
    revenue = tools.chiffre_affaires_total()
    monthly = tools.evolution_mensuelle()
    clients = tools.meilleurs_clients()
    information = tools.informations_generales()
    for result in (revenue, monthly, clients, information):
        if isinstance(result, str):
            raise ValueError(result)

    return {
        "total_revenue": revenue,
        "row_count": information["lignes"],
        "active_clients": len(clients),
        "monthly_revenue": monthly,
        "top_clients": clients,
        "sources": (tools.sources_for("chiffre_affaires_total", revenue)
                    + tools.sources_for("evolution_mensuelle", monthly)
                    + tools.sources_for("meilleurs_clients", clients)),
        "warnings": sales_warnings(tools.df, ["Date", "Client", "Chiffre_Affaires"]),
    }


def build_agent(excel_path, risk_paths):
    return ExcelAgent(excel_path, risk_files=risk_paths)


def ask_agent(request):
    excel_path = resolve_excel_file(request.file_name)
    if request.session_id:
        session = get_session(request.session_id)
        if session is None:
            raise LookupError("Session introuvable.")
        if session["file_name"] != excel_path.name:
            raise ValueError("La session n'appartient pas au fichier demande.")
    else:
        session = create_session(excel_path.name)

    risk_names = request.risk_file_names or [excel_path.name]
    risk_paths = [resolve_excel_file(name) for name in risk_names]
    agent = build_agent(excel_path, risk_paths)
    try:
        exchange = agent.ask_with_details(
            request.question,
            history=session["exchanges"][:5],
        )
    finally:
        http_client = getattr(agent, "http_client", None)
        if http_client is not None:
            http_client.close()

    session["exchanges"].insert(0, exchange)
    save_session(excel_path.name, session)
    return {
        "session_id": session["session_id"],
        "file_name": excel_path.name,
        "exchange": exchange,
    }
