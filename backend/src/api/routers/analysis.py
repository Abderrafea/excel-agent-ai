from fastapi import APIRouter, HTTPException, Query

from api.schemas import ComparisonRequest, DiagnosisRequest, ForecastRequest, RiskAnalysisRequest, SimulationRequest, SourceRequest
from data_lineage import preview, revision
from api.services import build_file_overview, resolve_excel_file
from tools import ExcelTools


router = APIRouter(prefix="/analysis", tags=["Analyses"])


def checked_result(result):
    if isinstance(result, str):
        raise HTTPException(status_code=422, detail=result)
    return {"result": result}


@router.get("/overview")
def file_overview(file_name: str = Query(min_length=1, max_length=512)):
    try:
        excel_path = resolve_excel_file(file_name)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    try:
        return {"result": build_file_overview(excel_path)}
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/sources")
def read_analysis_sources(request: SourceRequest):
    try:
        path = resolve_excel_file(request.file_name)
        data = ExcelTools(path).df
        if revision(data, path) != request.revision:
            raise HTTPException(status_code=409, detail="Le classeur ou sa configuration a changé. Relancez l’analyse.")
        return preview(data, request.filters.model_dump(exclude_unset=True), request.offset, request.limit)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except (ValueError, KeyError) as error:
        raise HTTPException(status_code=422, detail="Filtres ou colonnes sources invalides.") from error


@router.post("/forecast")
def sales_forecast(request: ForecastRequest):
    try:
        return checked_result(ExcelTools(resolve_excel_file(request.file_name)).prevoir_ventes())
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/diagnosis")
def sales_diagnosis(request: DiagnosisRequest):
    try:
        path = resolve_excel_file(request.file_name)
        return checked_result(ExcelTools(path).diagnostiquer_variation_ca(request.previous_month, request.current_month))
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/comparison")
def compare_files(request: ComparisonRequest):
    try:
        first = resolve_excel_file(request.first_file_name)
        second = resolve_excel_file(request.second_file_name)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return checked_result(ExcelTools(first).comparer_fichiers(second))


@router.post("/simulation")
def simulate_revenue(request: SimulationRequest):
    try:
        excel_path = resolve_excel_file(request.file_name)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    result = ExcelTools(excel_path).simuler_ca(
        request.price_change,
        request.quantity_change,
    )
    return checked_result(result)


@router.post("/risks")
def analyze_risks(request: RiskAnalysisRequest):
    try:
        paths = [resolve_excel_file(name) for name in request.file_names]
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    result = ExcelTools(paths[0], risk_files=paths).clients_a_risque(
        request.minimum_score,
        request.limit,
    )
    return checked_result(result)
