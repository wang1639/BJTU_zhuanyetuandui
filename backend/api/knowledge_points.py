from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from ..database import get_session
from ..models.schemas import KnowledgePointResponse, ResourceId
from ..services import knowledge_points
from .openapi import CHAPTER_ID, COURSE_ID, KNOWLEDGE_POINT_ID, json_example

router = APIRouter(prefix="/knowledge-points", tags=["知识点"])
DatabaseSession = Annotated[Session, Depends(get_session)]


@router.get(
    "",
    summary="查询知识点目录",
    description="两个筛选条件同时提供时取交集。没有匹配结果时返回空数组。",
    responses={200: json_example([
        {"id": KNOWLEDGE_POINT_ID, "name": "二叉树的遍历", "course_id": COURSE_ID, "chapter_id": CHAPTER_ID},
    ])},
)
def list_knowledge_points(
    db: DatabaseSession,
    course_id: Annotated[
        ResourceId | None,
        Query(description="按课程 ID 筛选。", openapi_examples={"sample": {"value": COURSE_ID}}),
    ] = None,
    chapter_id: Annotated[
        ResourceId | None,
        Query(description="按章节 ID 筛选。", openapi_examples={"sample": {"value": CHAPTER_ID}}),
    ] = None,
) -> list[KnowledgePointResponse]:
    return knowledge_points.list_knowledge_points(db, course_id, chapter_id)
