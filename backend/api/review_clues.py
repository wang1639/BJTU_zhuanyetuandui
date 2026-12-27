from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlmodel import Session

from ..database import get_session
from ..models.schemas import ErrorResponse, ResourceId, ReviewClueListItem, ReviewCluePatch, ReviewClueResponse, ReviewStatus
from ..services.review_clues import get_clue, list_clues, update_clue
from .openapi import CLUE_ID, KNOWLEDGE_POINT_ID, ClueIdPath, SessionIdPath, json_example, not_found
from .sessions import require_class_session

router = APIRouter(tags=["复习线索"], responses={404: {"model": ErrorResponse}})
DatabaseSession = Annotated[Session, Depends(get_session)]

SAMPLE_PROMPT = "请用自己的话回答「后序遍历什么时候访问根结点？」"
SAMPLE_REASON = "「二叉树的遍历」关联了学生记录的疑问。"


def require_published_clue(clue: ReviewClueResponse | None) -> ReviewClueResponse:
    if clue is None:
        raise HTTPException(404, detail={"detail": "线索不存在或未发布", "code": "CLUE_NOT_FOUND"})
    return clue


@router.get(
    "/sessions/{session_id}/review-clues",
    summary="查询课次的复习线索",
    description="返回有可用证据的线索。两个筛选条件同时提供时取交集，无匹配时返回空数组。",
    responses={
        200: json_example([{
            "id": CLUE_ID,
            "clue": SAMPLE_PROMPT,
            "reason": SAMPLE_REASON,
            "status": "pending",
            "evidence_summary": {"transcript": 1, "slide": 1, "note": 1, "question_mark": 1},
        }]),
        404: not_found("课次不存在", "SESSION_NOT_FOUND"),
    },
)
def list_session_review_clues(
    session_id: SessionIdPath,
    db: DatabaseSession,
    status: Annotated[
        ReviewStatus | None,
        Query(description="按线索状态筛选。", openapi_examples={"pending": {"value": "pending"}}),
    ] = None,
    knowledge_point_id: Annotated[
        ResourceId | None,
        Query(description="按知识点 ID 筛选。", openapi_examples={"sample": {"value": KNOWLEDGE_POINT_ID}}),
    ] = None,
) -> list[ReviewClueListItem]:
    require_class_session(db, session_id)
    return list_clues(db, session_id, status, knowledge_point_id)


@router.get(
    "/review-clues/{clue_id}",
    response_model_exclude_unset=True,
    summary="查询复习线索详情",
    description="返回线索、已保存的作答文本及可用证据。证据时间以秒为单位，课件页码从 1 开始。",
    responses={
        200: json_example({
            "id": CLUE_ID,
            "knowledge_point": "二叉树的遍历",
            "prompt": SAMPLE_PROMPT,
            "reason": SAMPLE_REASON,
            "status": "pending",
            "confidence": None,
            "student_answer": None,
            "modified_text": None,
            "evidence": [
                {"type": "transcript", "start_time": 42.5, "end_time": 69, "text": "先序遍历先访问根结点。"},
                {"type": "slide", "page": 1, "file_url": "https://example.com/binary-tree.pdf"},
                {"type": "note", "text": "先序是根、左、右。中序是左、根、右。"},
                {"type": "question_mark", "timestamp": None, "text": "后序遍历什么时候访问根结点？"},
            ],
        }),
        404: not_found("线索不存在或未发布", "CLUE_NOT_FOUND"),
    },
)
def get_review_clue(clue_id: ClueIdPath, db: DatabaseSession) -> ReviewClueResponse:
    return require_published_clue(get_clue(db, clue_id))


@router.patch(
    "/review-clues/{clue_id}",
    response_model_exclude_unset=True,
    summary="保存复盘状态和作答",
    description="省略的可选文本沿用已有内容，显式传 null 可清除。修改状态时须提交非空修改文本。",
    responses={404: not_found("线索不存在或未发布", "CLUE_NOT_FOUND")},
)
def patch_review_clue(
    clue_id: ClueIdPath,
    patch: Annotated[ReviewCluePatch, Body(openapi_examples={
        "modified": {"value": {
            "status": "modified",
            "student_answer": "先访问左子树。",
            "modified_text": "依次遍历左子树和右子树，最后访问根结点。",
        }},
    })],
    db: DatabaseSession,
) -> ReviewClueResponse:
    return require_published_clue(update_clue(db, clue_id, patch))
