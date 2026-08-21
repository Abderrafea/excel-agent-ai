from fastapi import APIRouter, HTTPException, Query, Response, status

from api.schemas import SharedReportCreate
from api.services import build_file_overview, resolve_excel_file
from memory import get_annotations, get_session
from shared_reports import (
    create_shared_report,
    get_shared_report,
    list_shared_reports,
    revoke_shared_report,
)


router = APIRouter(prefix="/reports", tags=["Rapports partages"])


@router.get("")
def list_reports(file_name: str | None = Query(default=None, max_length=512)):
    return list_shared_reports(file_name)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_report(request: SharedReportCreate):
    session = get_session(request.session_id) if request.session_id else None
    if request.session_id and session is None:
        raise HTTPException(status_code=404, detail="Session introuvable.")

    file_name = request.file_name or (session or {}).get("file_name")
    if not file_name:
        raise HTTPException(
            status_code=422,
            detail="Un fichier ou une session est necessaire pour creer le rapport.",
        )
    if session and session["file_name"] != file_name:
        raise HTTPException(
            status_code=400,
            detail="La session n'appartient pas au fichier demande.",
        )

    try:
        excel_path = resolve_excel_file(file_name)
        overview = build_file_overview(excel_path)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    return create_shared_report(
        file_name=file_name,
        title=request.title or (session or {}).get("title"),
        exchanges=(session or {}).get("exchanges", []),
        overview=overview,
        annotations=get_annotations(file_name),
        comparison=request.comparison,
        simulation=request.simulation,
        alerts=request.alerts,
        risk_analysis=request.risk_analysis,
        displayed_chart=request.displayed_chart,
        validity_days=request.validity_days,
    )


@router.get("/{report_id}")
def read_report(report_id: str):
    report = get_shared_report(report_id)
    if report is None:
        raise HTTPException(
            status_code=404,
            detail="Rapport introuvable, expire ou desactive.",
        )
    return report


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_report(report_id: str):
    if not revoke_shared_report(report_id):
        raise HTTPException(status_code=404, detail="Rapport introuvable.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
