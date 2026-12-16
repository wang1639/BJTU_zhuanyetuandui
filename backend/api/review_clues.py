from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from ..database import get_session
from ..models.schemas import ErrorResponse, ResourceId, ReviewClueListItem, ReviewCluePatch, ReviewClueResponse, ReviewStatus
from ..services.review_clues import get_clue, list_clues, update_clue
from .sessions import require_class_session

router = APIRouter(tags=["复习线索"], responses={404: {"model": ErrorResponse}})
DatabaseSession = Annotated[Session, Depends(get_session)]


def require_published_clue(clue: ReviewClueResponse | None) -> ReviewClueResponse:
    if clue is None:
        raise HTTPException(404, detail={"detail": "线索不存在或未发布", "code": "CLUE_NOT_FOUND"})
    return clue


@router.get("/sessions/{session_id}/review-clues")
def list_session_review_clues(
    session_id: ResourceId,
    db: DatabaseSession,
    status: ReviewStatus | None = None,
    knowledge_point_id: ResourceId | None = None,
) -> list[ReviewClueListItem]:
    require_class_session(db, session_id)
    return list_clues(db, session_id, status, knowledge_point_id)


@router.get("/review-clues/{clue_id}")
def get_review_clue(clue_id: ResourceId, db: DatabaseSession) -> ReviewClueResponse:
    return require_published_clue(get_clue(db, clue_id))


@router.patch("/review-clues/{clue_id}")
def patch_review_clue(clue_id: ResourceId, patch: ReviewCluePatch, db: DatabaseSession) -> ReviewClueResponse:
    return require_published_clue(update_clue(db, clue_id, patch))
