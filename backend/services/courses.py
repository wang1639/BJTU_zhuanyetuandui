from sqlalchemy import func
from sqlmodel import Session, select

from ..models import ClassSession, Course, Material
from ..models.schemas import ClassSessionResponse, CourseResponse, MaterialStatus


def list_courses(db: Session) -> list[CourseResponse]:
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


def list_course_sessions(db: Session, course_id: str) -> list[ClassSessionResponse] | None:
    if db.get(Course, course_id) is None:
        return None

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
