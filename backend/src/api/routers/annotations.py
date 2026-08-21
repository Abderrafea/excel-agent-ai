from fastapi import APIRouter, HTTPException, Query, Response, status

from api.schemas import AnnotationCreate
from api.services import resolve_excel_file
from memory import delete_annotation, get_annotations, save_annotation


router = APIRouter(prefix="/annotations", tags=["Annotations"])


@router.get("")
def list_annotations(file_name: str = Query(min_length=1, max_length=512)):
    try:
        excel_path = resolve_excel_file(file_name)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return get_annotations(excel_path.name)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_annotation(request: AnnotationCreate):
    try:
        excel_path = resolve_excel_file(request.file_name)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return save_annotation({
        "file_name": excel_path.name,
        "target_type": request.target_type,
        "target": request.target,
        "comment": request.comment,
    })


@router.delete("/{annotation_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_annotation(annotation_id: str):
    delete_annotation(annotation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
