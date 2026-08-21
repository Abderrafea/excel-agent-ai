from fastapi import APIRouter, HTTPException

from api.schemas import QuestionRequest, QuestionResponse
from api.services import ask_agent, resolve_excel_file
from memory import get_file_sessions, get_session


router = APIRouter(tags=["Conversations"])


@router.get("/files/{file_name}/sessions")
def list_sessions(file_name: str):
    try:
        excel_path = resolve_excel_file(file_name)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return get_file_sessions(excel_path.name)


@router.get("/sessions/{session_id}")
def read_session(session_id: str):
    session = get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session introuvable.")
    return session


@router.post("/questions", response_model=QuestionResponse)
def ask_question(request: QuestionRequest):
    try:
        return ask_agent(request)
    except (FileNotFoundError, LookupError) as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        status_code = 503 if "GROQ_API_KEY" in str(error) else 400
        raise HTTPException(status_code=status_code, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
