from sqlalchemy import CheckConstraint, UniqueConstraint

from .schemas import (
    ClassSessionCreate,
    ClueEvidenceCreate,
    CourseCreate,
    KnowledgePointCreate,
    MaterialCreate,
    MediaLinkCreate,
    NoteCreate,
    ReviewActionCreate,
    ReviewClueCreate,
    SlideCreate,
    TranscriptSegmentCreate,
)


class Course(CourseCreate, table=True):
    __tablename__ = "course"


class ClassSession(ClassSessionCreate, table=True):
    __tablename__ = "class_session"


class Material(MaterialCreate, table=True):
    __tablename__ = "material"


class TranscriptSegment(TranscriptSegmentCreate, table=True):
    __tablename__ = "transcript_segment"
    __table_args__ = (
        CheckConstraint(
            "(start_time IS NULL AND end_time IS NULL) OR "
            "(start_time IS NOT NULL AND end_time IS NOT NULL "
            "AND start_time >= 0 AND end_time >= start_time)",
            name="ck_transcript_time_range",
        ),
    )


class Slide(SlideCreate, table=True):
    __tablename__ = "slide"
    __table_args__ = (
        CheckConstraint("page >= 1", name="ck_slide_page"),
        UniqueConstraint("material_id", "page", name="uq_slide_material_page"),
    )


class MediaLink(MediaLinkCreate, table=True):
    __tablename__ = "media_link"


class Note(NoteCreate, table=True):
    __tablename__ = "note"
    __table_args__ = (
        CheckConstraint("timestamp IS NULL OR timestamp >= 0", name="ck_note_timestamp"),
        CheckConstraint(
            "is_question_mark = 0 OR (text IS NOT NULL AND length(trim(text)) > 0)",
            name="ck_question_mark_text",
        ),
    )


class KnowledgePoint(KnowledgePointCreate, table=True):
    __tablename__ = "knowledge_point"


class ReviewClue(ReviewClueCreate, table=True):
    __tablename__ = "review_clue"
    __table_args__ = (
        CheckConstraint("confidence BETWEEN 0 AND 1", name="ck_clue_confidence"),
    )


class ClueEvidence(ClueEvidenceCreate, table=True):
    __tablename__ = "clue_evidence"
    __table_args__ = (
        CheckConstraint(
            "(type = 'transcript' AND transcript_segment_id IS NOT NULL "
            "AND slide_id IS NULL AND note_id IS NULL) OR "
            "(type = 'slide' AND transcript_segment_id IS NULL "
            "AND slide_id IS NOT NULL AND note_id IS NULL) OR "
            "(type IN ('note', 'question_mark') AND transcript_segment_id IS NULL "
            "AND slide_id IS NULL AND note_id IS NOT NULL)",
            name="ck_evidence_source",
        ),
    )


class ReviewAction(ReviewActionCreate, table=True):
    __tablename__ = "review_action"
    __table_args__ = (
        CheckConstraint("created_at >= 0", name="ck_action_created_at"),
        CheckConstraint(
            "status <> 'modified' OR (modified_text IS NOT NULL AND length(trim(modified_text)) > 0)",
            name="ck_action_modified_text",
        ),
    )
