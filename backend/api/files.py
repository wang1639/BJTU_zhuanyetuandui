from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlmodel import Session

from ..database import get_session
from ..models import Material
from ..models.schemas import ErrorResponse, ResourceId
from ..services.materials import material_file_url, material_path

router = APIRouter(tags=["文件"])
DatabaseSession = Annotated[Session, Depends(get_session)]


@router.get("/files/{material_id}", responses={404: {"model": ErrorResponse}})
def get_material_file(material_id: ResourceId, db: DatabaseSession) -> FileResponse:
    material = db.get(Material, material_id)
    if material is None or material_file_url(material) is None:
        raise HTTPException(404, detail={"detail": "材料文件不存在", "code": "FILE_NOT_FOUND"})
    return FileResponse(material_path(material))
