from sqlmodel import Session, select

from ..models import KnowledgePoint
from ..models.schemas import KnowledgePointResponse


def list_knowledge_points(
    db: Session,
    course_id: str | None,
    chapter_id: str | None,
) -> list[KnowledgePointResponse]:
    statement = select(KnowledgePoint)
    if course_id is not None:
        statement = statement.where(KnowledgePoint.course_id == course_id)
    if chapter_id is not None:
        statement = statement.where(KnowledgePoint.chapter_id == chapter_id)

    statement = statement.order_by(KnowledgePoint.course_id, KnowledgePoint.id)
    return [KnowledgePointResponse.model_validate(point) for point in db.exec(statement)]
