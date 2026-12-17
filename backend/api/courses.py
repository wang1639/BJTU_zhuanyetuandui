from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlmodel import Session, select

from ..database import get_session
from ..models import ClassSession, Course, Material
from ..models.schemas import (
    ClassSessionResponse,
    ClassSessionUpdate,
    CourseCreateRequest,
    CourseResponse,
    ErrorResponse,
    MaterialStatus,
    ResourceId,
)

router = APIRouter(prefix="/courses", tags=["课程"])
DatabaseSession = Annotated[Session, Depends(get_session)]


@router.get("")
def list_courses(db: DatabaseSession) -> list[CourseResponse]:
    session_counts = (
        select(ClassSession.course_id, func.count().label("session_count"))
        .group_by(ClassSession.course_id)
        .subquery()
    )
    statement = (
        select(Course, func.coalesce(session_counts.c.session_count, 0))
        .outerjoin(session_counts, session_counts.c.course_id == Course.id)
        .order_by(Course.name, Course.id)
    )
    return [
        CourseResponse(id=course.id, name=course.name, course_code=course.course_code, session_count=count)
        for course, count in db.exec(statement)
    ]


@router.post("", status_code=201, responses={409: {"model": ErrorResponse}})
def create_course(payload: CourseCreateRequest, db: DatabaseSession) -> CourseResponse:
    course_code = payload.course_code or f"COURSE-{uuid4().hex[:8].upper()}"
    existing = db.exec(select(Course).where(Course.course_code == course_code)).first()
    if existing is not None:
        raise HTTPException(409, detail={"detail": "课程编码已存在", "code": "COURSE_CODE_EXISTS"})

    course = Course(
        id=f"course-{uuid4().hex}",
        name=payload.name,
        course_code=course_code,
    )
    db.add(course)
    db.commit()
    return CourseResponse(
        id=course.id,
        name=course.name,
        course_code=course.course_code,
        session_count=0,
    )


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


@router.get("/{course_id}/sessions", responses={404: {"model": ErrorResponse}})
def list_course_sessions(course_id: ResourceId, db: DatabaseSession) -> list[ClassSessionResponse]:
    if db.get(Course, course_id) is None:
        raise HTTPException(404, detail={"detail": "课程不存在", "code": "COURSE_NOT_FOUND"})

    has_completed_material = (
        select(Material.id)
        .where(Material.session_id == ClassSession.id, Material.status == MaterialStatus.completed)
        .exists()
    )
    statement = (
        select(ClassSession, has_completed_material)
        .where(ClassSession.course_id == course_id)
        .order_by(ClassSession.date.desc(), ClassSession.id)
    )
    return [
        ClassSessionResponse(
            id=class_session.id,
            title=class_session.title,
            date=class_session.date,
            material_status=MaterialStatus.completed if has_material else MaterialStatus.pending,
        )
        for class_session, has_material in db.exec(statement)
    ]
