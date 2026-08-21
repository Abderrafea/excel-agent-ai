from fastapi import APIRouter, HTTPException, Response, status

from alerts import evaluate_alerts
from api.schemas import AlertEvaluationRequest, AlertRuleCreate
from api.services import resolve_excel_file
from memory import delete_alert, get_alerts, save_alert


router = APIRouter(prefix="/alerts", tags=["Alertes"])


@router.get("")
def list_alert_rules():
    return get_alerts()


@router.post("", status_code=status.HTTP_201_CREATED)
def create_alert_rule(request: AlertRuleCreate):
    alert = {
        "type": request.type,
        "seuil": request.threshold,
    }
    save_alert(alert)
    return alert


@router.delete("/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_alert_rule(alert_id: str):
    if not any(item.get("alert_id") == alert_id for item in get_alerts()):
        raise HTTPException(status_code=404, detail="Alerte introuvable.")
    delete_alert(alert_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/evaluate")
def evaluate_alert_rules(request: AlertEvaluationRequest):
    try:
        excel_path = resolve_excel_file(request.file_name)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return evaluate_alerts(excel_path, get_alerts())
