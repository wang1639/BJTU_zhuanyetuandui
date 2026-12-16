from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..database import get_session
from ..models import KnowledgePoint
from ..models.schemas import KnowledgePointResponse, ResourceId

router = APIRouter(prefix="/knowledge-points", tags=["知识点"])
DatabaseSession = Annotated[Session, Depends(get_session)]


@router.get("")
def list_knowledge_points(
    db: DatabaseSession,
    course_id: ResourceId | None = None,
    chapter_id: ResourceId | None = None,
) -> list[KnowledgePointResponse]:
    statement = select(KnowledgePoint)
    if course_id is not None:
        statement = statement.where(KnowledgePoint.course_id == course_id)
    if chapter_id is not None:
        statement = statement.where(KnowledgePoint.chapter_id == chapter_id)

    statement = statement.order_by(KnowledgePoint.course_id, KnowledgePoint.id)
    return [KnowledgePointResponse.model_validate(point) for point in db.exec(statement)]
