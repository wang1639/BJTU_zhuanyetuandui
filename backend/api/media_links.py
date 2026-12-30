from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlmodel import Session, select

from ..database import get_session
from ..models import MediaLink
from ..models.schemas import ErrorResponse, MediaLinkResponse, MediaLinkUpdate, ResourceId
from ..services.materials import delete_media_link
from .sessions import require_class_session

router = APIRouter(tags=["视频外链"], responses={404: {"model": ErrorResponse}})
DatabaseSession = Annotated[Session, Depends(get_session)]


@router.get("/sessions/{session_id}/media-links")
def list_session_media_links(session_id: ResourceId, db: DatabaseSession) -> list[MediaLinkResponse]:
    require_class_session(db, session_id)
    links = db.exec(
        select(MediaLink).where(MediaLink.session_id == session_id).order_by(MediaLink.id)
    ).all()
    return [MediaLinkResponse.model_validate(link) for link in links]


@router.post("/sessions/{session_id}/media-links", status_code=201)
def create_session_media_link(
    session_id: ResourceId,
    payload: MediaLinkUpdate,
    db: DatabaseSession,
) -> MediaLinkResponse:
    require_class_session(db, session_id)
    link = MediaLink(
        id=f"media-{uuid4().hex}",
        session_id=session_id,
        kind=payload.kind,
        title=payload.title,
        url=payload.url,
    )
    db.add(link)
    db.commit()
    return MediaLinkResponse.model_validate(link)


@router.delete(
    "/media-links/{link_id}",
    status_code=204,
    summary="删除视频链接",
    description="删除视频链接及对应的转写任务、自动生成的转写材料和关联证据；没有剩余证据的线索会同步移除。",
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
def delete_media_link_endpoint(link_id: ResourceId, db: DatabaseSession) -> Response:
    delete_media_link(db, link_id)
    return Response(status_code=204)
