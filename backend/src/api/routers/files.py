import os

from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile, status

from alerts import evaluate_alerts
from api.schemas import FileInfo, UploadResult, WorkbookMapping
from api.services import excel_file_info, import_directory, resolve_excel_file
from file_store import list_excel_files, save_excel_content
from memory import get_alerts
from tools import ExcelTools
from groq import APIError
from pydantic import ValidationError
from workbook_reader import (
    read_structure, save_mapping, saved_mapping, suggest_mapping,
    suggest_mapping_with_ai, validate_mapping, workbook_fingerprint,
)


router = APIRouter(prefix="/files", tags=["Fichiers Excel"])


@router.get("", response_model=list[FileInfo])
def list_files():
    return [
        excel_file_info(path)
        for path in list_excel_files(import_directory())
    ]


@router.post("", response_model=list[UploadResult])
async def upload_files(files: list[UploadFile] = File(...)):
    maximum_size = int(os.getenv("MAX_UPLOAD_MB", "20")) * 1024 * 1024
    results = []

    for uploaded_file in files:
        original_name = uploaded_file.filename or "fichier_excel"
        try:
            content = await uploaded_file.read(maximum_size + 1)
            if len(content) > maximum_size:
                raise ValueError(
                    f"Le fichier depasse la limite de {maximum_size // 1024 // 1024} Mo."
                )
            result = save_excel_content(
                original_name,
                content,
                import_directory(),
            )
            alert_evaluation = None
            if result["status"] == "saved":
                try:
                    alert_evaluation = {
                        "file_name": result["path"].name,
                        **evaluate_alerts(result["path"], get_alerts()),
                    }
                except Exception as error:
                    alert_evaluation = {
                        "file_name": result["path"].name,
                        "alerts": [],
                        "error": str(error),
                    }
            results.append({
                "status": result["status"],
                "original_name": original_name,
                "file": excel_file_info(result["path"]),
                "alert_evaluation": alert_evaluation,
            })
        except Exception as error:
            results.append({
                "status": "error",
                "original_name": original_name,
                "error": str(error),
            })
        finally:
            await uploaded_file.close()

    return results


def resolve_workbook(name):
    try:
        return resolve_excel_file(name)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/{name}/structure")
def workbook_structure(name: str):
    path = resolve_workbook(name)
    sheets = read_structure(path)
    existing = saved_mapping(workbook_fingerprint(path))
    return {"sheets": sheets, "mapping": existing or suggest_mapping(sheets), "confirmed": existing is not None}


@router.post("/{name}/suggest-mapping")
def ai_mapping(name: str):
    sheets = read_structure(resolve_workbook(name))
    try:
        candidate = WorkbookMapping.model_validate(suggest_mapping_with_ai(sheets))
        return {"mapping": validate_mapping(sheets, candidate.model_dump(), require_core=False)}
    except (ValueError, ValidationError, APIError) as error:
        raise HTTPException(
            status_code=422, detail="Suggestions IA indisponibles. Vérifiez la configuration Groq ou choisissez les colonnes manuellement."
        ) from error


@router.put("/{name}/mapping")
def configure_workbook(name: str, request: WorkbookMapping):
    path = resolve_workbook(name)
    try:
        save_mapping(path, request.model_dump())
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {"mapping": request}


@router.get("/{name}/quality")
def workbook_quality(name: str, offset: int = Query(0, ge=0)):
    return ExcelTools(resolve_workbook(name)).analyser_qualite_donnees(offset=offset)


@router.delete("/{file_name}", status_code=status.HTTP_204_NO_CONTENT)
def delete_file(file_name: str):
    try:
        excel_path = resolve_excel_file(file_name)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    excel_path.unlink()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
