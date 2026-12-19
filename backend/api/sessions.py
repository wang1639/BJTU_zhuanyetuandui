from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlmodel import Session, select
from starlette.datastructures import UploadFile as FormUploadFile

from ..database import get_session
from ..models import ClassSession, Material, Note
from ..models.schemas import (
    ErrorResponse,
    MaterialListItem,
    MaterialResponse,
    MaterialType,
    ResourceId,
    TimelineResponse,
)
from ..services.materials import material_file_url, save_material
from ..services.timeline import build_timeline
from .openapi import KNOWLEDGE_POINT_ID, SessionIdPath, json_example, not_found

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
    caption: Annotated[str | None, Form()] = None,
) -> MaterialResponse:
    require_class_session(db, session_id)
    return save_material(db, session_id, type, file, caption)


@router.get("/{session_id}/materials", responses={404: {"model": ErrorResponse}})
def list_session_materials(session_id: ResourceId, db: DatabaseSession) -> list[MaterialListItem]:
    require_class_session(db, session_id)
    materials = db.exec(
        select(Material).where(Material.session_id == session_id).order_by(Material.id)
    ).all()
    result: list[MaterialListItem] = []
    for material in materials:
        caption = None
        if material.type == MaterialType.note:
            note = db.exec(
                select(Note).where(Note.material_id == material.id).order_by(Note.id)
            ).first()
            caption = note.text if note else None
        result.append(MaterialListItem(
            material_id=material.id,
            type=material.type,
            filename=material.filename,
            status=material.status,
            file_url=material_file_url(material),
            caption=caption,
        ))
    return result


@router.get(
    "/{session_id}/timeline",
    summary="查询课次时间轴",
    description="时间单位为秒，按开始时间升序，无时间的条目排在末尾。课件页码从 1 开始。",
    responses={
        200: json_example({"timeline_items": [{
            "start_time": None,
            "end_time": None,
            "transcript": None,
            "slide_id": "slide-ds-001",
            "page": 1,
            "note_excerpt": None,
            "question_mark": None,
            "knowledge_point_ids": [KNOWLEDGE_POINT_ID],
        }]}),
        404: not_found("课次不存在", "SESSION_NOT_FOUND"),
    },
)
def get_timeline(session_id: SessionIdPath, db: DatabaseSession) -> TimelineResponse:
    return build_timeline(db, require_class_session(db, session_id))
