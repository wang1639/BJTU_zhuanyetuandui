from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from sqlmodel import Session, select
from starlette.datastructures import UploadFile as FormUploadFile

from ..database import get_session
from ..models import ClassSession, Material, Note, OCRResult
from ..models.schemas import (
    ErrorResponse,
    KnowledgeGraphResponse,
    MaterialListItem,
    MaterialResponse,
    MaterialType,
    ReanalysisResponse,
    ResourceId,
    TimelineResponse,
)
from ..services.materials import delete_material, material_file_url, save_material
from ..services.knowledge_graph import build_knowledge_graph
from ..services.reanalysis import reanalyze_session
from ..services.timeline import build_timeline
from .openapi import KNOWLEDGE_POINT_ID, SessionIdPath, json_example, not_found

router = APIRouter(prefix="/sessions", tags=["课次"])
DatabaseSession = Annotated[Session, Depends(get_session)]


def require_class_session(db: Session, session_id: str) -> ClassSession:
    class_session = db.get(ClassSession, session_id)
    if class_session is None:
        raise HTTPException(404, detail={"detail": "课次不存在", "code": "SESSION_NOT_FOUND"})
    return class_session


async def validate_upload_form(request: Request) -> None:
    form = await request.form()
    items = form.multi_items()
    if len(items) != len(form) or set(form) - {"file", "type", "caption"}:
        raise HTTPException(422, detail={"detail": "上传表单含有重复或未知字段", "code": "VALIDATION_ERROR"})
    if not isinstance(form.get("file"), FormUploadFile):
        raise HTTPException(422, detail={"detail": "每次须上传一个文件", "code": "VALIDATION_ERROR"})
    if not isinstance(form.get("type"), str) or not isinstance(form.get("caption", ""), str):
        raise HTTPException(422, detail={"detail": "材料类型和摘要须为文本", "code": "VALIDATION_ERROR"})


@router.post(
    "/{session_id}/materials",
    status_code=201,
    summary="上传课次材料",
    description="每次上传一个文件，文件须大于 0 字节且不超过 50 MiB。上传图片笔记时可提供摘要。",
    dependencies=[Depends(validate_upload_form)],
    responses={
        201: json_example({
            "material_id": "material-001", "type": "note", "filename": "notes.txt", "status": "pending",
        }),
        400: {"model": ErrorResponse},
        404: not_found("课次不存在", "SESSION_NOT_FOUND"),
        413: {"model": ErrorResponse},
        415: {"model": ErrorResponse},
    },
)
def upload_material(
    session_id: SessionIdPath,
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
                select(Note).outerjoin(OCRResult, OCRResult.note_id == Note.id)
                .where(Note.material_id == material.id, OCRResult.id.is_(None))
                .order_by(Note.id)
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


@router.delete(
    "/{session_id}/materials/{material_id}",
    status_code=204,
    summary="删除课次材料",
    description="删除材料文件及其识别结果、时间轴内容和关联证据；没有剩余证据的线索会同步移除。",
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
)
def delete_session_material(
    session_id: ResourceId, material_id: ResourceId, db: DatabaseSession,
) -> Response:
    require_class_session(db, session_id)
    delete_material(db, session_id, material_id)
    return Response(status_code=204)


@router.post(
    "/{session_id}/reanalyze",
    summary="重新分析当前材料",
    description="复用现有 OCR 与视频转写结果，重新解析 PDF/文本笔记并按当前知识点重建自动生成的复习线索。",
    responses={404: {"model": ErrorResponse}},
)
def reanalyze_session_materials(session_id: ResourceId, db: DatabaseSession) -> ReanalysisResponse:
    require_class_session(db, session_id)
    return reanalyze_session(db, session_id)


@router.get(
    "/{session_id}/knowledge-graph",
    summary="获取课件知识图谱",
    description="根据当前课次已解析的课件页面和知识点生成概念图谱；知识点会标记疑似遗漏或关联来源。",
    responses={404: {"model": ErrorResponse}},
)
def get_session_knowledge_graph(
    session_id: ResourceId, db: DatabaseSession,
) -> KnowledgeGraphResponse:
    require_class_session(db, session_id)
    return build_knowledge_graph(db, session_id)


@router.get(
    "/{session_id}/timeline",
    response_model_exclude_unset=True,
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
