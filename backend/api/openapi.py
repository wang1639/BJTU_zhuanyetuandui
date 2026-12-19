from typing import Annotated

from fastapi import Path

from ..models.schemas import ErrorResponse, ResourceId

COURSE_ID = "course-data-structures"
SESSION_ID = "session-ds-tree"
CLUE_ID = "clue-ds-traversal"
KNOWLEDGE_POINT_ID = "kp-ds-traversal"
CHAPTER_ID = "chapter-ds-tree"


CourseIdPath = Annotated[ResourceId, Path(
    description="课程 ID。",
    openapi_examples={"sample": {"value": COURSE_ID}},
)]
SessionIdPath = Annotated[ResourceId, Path(
    description="课次 ID。",
    openapi_examples={"sample": {"value": SESSION_ID}},
)]
ClueIdPath = Annotated[ResourceId, Path(
    description="已发布的复习线索 ID。",
    openapi_examples={"sample": {"value": CLUE_ID}},
)]


def json_example(value: object) -> dict:
    return {"content": {"application/json": {"example": value}}}


def not_found(detail: str, code: str) -> dict:
    return {"model": ErrorResponse, **json_example({"detail": detail, "code": code})}
