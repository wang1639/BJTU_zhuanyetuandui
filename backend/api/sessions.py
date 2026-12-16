from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlmodel import Session
from starlette.datastructures import UploadFile as FormUploadFile

from ..database import get_session
from ..models import ClassSession
from ..models.schemas import ErrorResponse, MaterialResponse, MaterialType, ResourceId, TimelineResponse
from ..services.materials import save_material
from ..services.timeline import build_timeline

router = APIRouter(prefix="/sessions", tags=["课次"])
DatabaseSession = Annotated[Session, Depends(get_session)]


def require_class_session(db: Session, session_id: str) -> ClassSession:
    class_session = db.get(ClassSession, session_id)
    if class_session is None:
        raise HTTPException(404, detail={"detail": "课次不存在", "code": "SESSION_NOT_FOUND"})
    return class_session


async def require_single_file(request: Request) -> None:
    form = await request.form()
    file_count = sum(isinstance(value, FormUploadFile) for _, value in form.multi_items())
    if file_count != 1:
        raise HTTPException(422, detail={"detail": "每次须上传一个文件", "code": "VALIDATION_ERROR"})


@router.post(
    "/{session_id}/materials",
    status_code=201,
    dependencies=[Depends(require_single_file)],
    responses={code: {"model": ErrorResponse} for code in (400, 404, 413, 415)},
)
def upload_material(
    session_id: ResourceId,
    db: DatabaseSession,
    type: Annotated[MaterialType, Form()],
    file: Annotated[UploadFile, File()],
) -> MaterialResponse:
    require_class_session(db, session_id)
    return save_material(db, session_id, type, file)


@router.get("/{session_id}/timeline", responses={404: {"model": ErrorResponse}})
def get_timeline(session_id: ResourceId, db: DatabaseSession) -> TimelineResponse:
    return build_timeline(db, require_class_session(db, session_id))
