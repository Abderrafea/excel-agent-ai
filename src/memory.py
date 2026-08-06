import json
from datetime import datetime
from pathlib import Path
from uuid import uuid4


MEMORY_DIR = Path(__file__).resolve().parent.parent / "memory"
MEMORY_FILE = MEMORY_DIR / "conversation_history.json"


def current_time():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def load_memory():
    if not MEMORY_FILE.exists():
        return {"files": {}}

    try:
        with MEMORY_FILE.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except json.JSONDecodeError:
        return {"files": {}}

    if "files" not in data:
        data["files"] = {}

    return data


def save_memory(data):
    MEMORY_DIR.mkdir(exist_ok=True)

    with MEMORY_FILE.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2, default=str)


def get_session_title(session):
    exchanges = session.get("exchanges", [])

    if not exchanges:
        return "Session sans question"

    first_exchange = exchanges[-1]
    return first_exchange.get("question", "Session sans question")


def prepare_session(session):
    session["title"] = get_session_title(session)
    return session


def get_file_sessions(file_name):
    data = load_memory()
    file_memory = data["files"].get(file_name, {"sessions": []})
    sessions = [
        prepare_session(session)
        for session in file_memory.get("sessions", [])
        if session.get("exchanges")
    ]
    return sorted(sessions, key=lambda session: session.get("updated_at", ""), reverse=True)


def create_session(file_name):
    now = current_time()

    return {
        "session_id": str(uuid4()),
        "file_name": file_name,
        "title": "Session sans question",
        "created_at": now,
        "updated_at": now,
        "exchanges": []
    }


def save_session(file_name, session):
    if not session.get("exchanges"):
        return

    data = load_memory()
    file_memory = data["files"].setdefault(file_name, {"sessions": []})
    sessions = file_memory.setdefault("sessions", [])

    session["title"] = get_session_title(session)
    session["updated_at"] = current_time()

    sessions = [
        saved_session
        for saved_session in sessions
        if saved_session.get("session_id") != session.get("session_id")
    ]
    sessions.insert(0, session)
    file_memory["sessions"] = sorted(
        [saved_session for saved_session in sessions if saved_session.get("exchanges")],
        key=lambda saved_session: saved_session.get("updated_at", ""),
        reverse=True
    )

    save_memory(data)



def get_alerts():
    alerts = load_memory().get("alerts", [])
    unique_alerts = []
    seen_types = set()
    for alert in alerts:
        alert_type = alert.get("type")
        if alert_type not in seen_types:
            unique_alerts.append(alert)
            seen_types.add(alert_type)
    return unique_alerts

def save_alert(alert):
    data = load_memory()
    alerts = data.setdefault("alerts", [])
    alert["alert_id"] = alert.get("alert_id", str(uuid4()))
    data["alerts"] = [
        item
        for item in alerts
        if item.get("type") != alert.get("type")
    ]
    data["alerts"].insert(0, alert)
    save_memory(data)

def delete_alert(alert_id):
    data = load_memory()
    data["alerts"] = [item for item in data.get("alerts", []) if item.get("alert_id") != alert_id]
    save_memory(data)


def get_annotations(file_name):
    annotations = load_memory().get("annotations", [])
    return sorted(
        [
            annotation
            for annotation in annotations
            if annotation.get("file_name") == file_name
        ],
        key=lambda annotation: annotation.get("created_at", ""),
        reverse=True,
    )


def save_annotation(annotation):
    data = load_memory()
    annotations = data.setdefault("annotations", [])
    annotation["annotation_id"] = annotation.get(
        "annotation_id",
        str(uuid4()),
    )
    annotation["created_at"] = annotation.get(
        "created_at",
        current_time(),
    )
    data["annotations"] = [
        saved_annotation
        for saved_annotation in annotations
        if saved_annotation.get("annotation_id")
        != annotation["annotation_id"]
    ]
    data["annotations"].insert(0, annotation)
    save_memory(data)
    return annotation


def delete_annotation(annotation_id):
    data = load_memory()
    data["annotations"] = [
        annotation
        for annotation in data.get("annotations", [])
        if annotation.get("annotation_id") != annotation_id
    ]
    save_memory(data)
