from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.dialects.sqlite import insert
from sqlmodel import Session

from ..database import get_session
from ..models import ClassSession, Course
from ..models.schemas import (
    ClassSessionResponse,
    ClassSessionUpdate,
    CourseCreateRequest,
    CourseResponse,
    ErrorResponse,
    MaterialStatus,
    ResourceId,
)
from ..services import courses
from .openapi import COURSE_ID, SESSION_ID, CourseIdPath, json_example, not_found

router = APIRouter(prefix="/courses", tags=["课程"])
DatabaseSession = Annotated[Session, Depends(get_session)]


@router.get(
    "",
    summary="查询课程列表",
    description="返回全部课程及各自的课次数。没有课程时返回空数组。",
    responses={200: json_example([
        {"id": COURSE_ID, "name": "数据结构", "course_code": "CS-DS", "session_count": 1},
    ])},
)
def list_courses(db: DatabaseSession) -> list[CourseResponse]:
    return courses.list_courses(db)


@router.post("", status_code=201, responses={409: {"model": ErrorResponse}})
def create_course(payload: CourseCreateRequest, db: DatabaseSession) -> CourseResponse:
    course_code = payload.course_code or f"COURSE-{uuid4().hex[:8].upper()}"
    course = CourseResponse(
        id=f"course-{uuid4().hex}",
        name=payload.name,
        course_code=course_code,
        session_count=0,
    )
    statement = (
        insert(Course)
        .values(id=course.id, name=course.name, course_code=course.course_code)
        .on_conflict_do_nothing(index_elements=[Course.course_code])
    )
    if db.execute(statement).rowcount == 0:
        db.rollback()
        raise HTTPException(409, detail={"detail": "课程编码已存在", "code": "COURSE_CODE_EXISTS"})
    db.commit()
    return course


@router.post("/{course_id}/sessions", status_code=201, responses={404: {"model": ErrorResponse}})
def create_course_session(
    course_id: ResourceId,
    payload: ClassSessionUpdate,
    db: DatabaseSession,
) -> ClassSessionResponse:
    if db.get(Course, course_id) is None:
        raise HTTPException(404, detail={"detail": "课程不存在", "code": "COURSE_NOT_FOUND"})

    class_session = ClassSession(
        id=f"session-{uuid4().hex}",
        course_id=course_id,
        title=payload.title,
        date=payload.date,
    )
    db.add(class_session)
    db.commit()
    return ClassSessionResponse(
        id=class_session.id,
        title=class_session.title,
        date=class_session.date,
        material_status=MaterialStatus.pending,
    )


@router.get(
    "/{course_id}/sessions",
    summary="查询课程的课次列表",
    description="按日期倒序返回。至少一份材料就绪时课次状态为 completed，否则为 pending。",
    responses={
        200: json_example([
            {"id": SESSION_ID, "title": "二叉树的遍历", "date": "2026-12-16", "material_status": "completed"},
        ]),
        404: not_found("课程不存在", "COURSE_NOT_FOUND"),
    },
)
def list_course_sessions(course_id: CourseIdPath, db: DatabaseSession) -> list[ClassSessionResponse]:
    sessions = courses.list_course_sessions(db, course_id)
    if sessions is None:
        raise HTTPException(404, detail={"detail": "课程不存在", "code": "COURSE_NOT_FOUND"})
    return sessions
