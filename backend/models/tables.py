from time import time

from sqlalchemy import CheckConstraint, Enum as DatabaseEnum, UniqueConstraint
from sqlmodel import Field

from .schemas import (
    ClassSessionCreate,
    ClueEvidenceCreate,
    Confidence,
    CourseCreate,
    KnowledgePointCreate,
    MaterialCreate,
    MediaLinkCreate,
    NoteCreate,
    ReviewActionCreate,
    ReviewClueCreate,
    Record,
    ResourceId,
    SlideCreate,
    TranscriptSegmentCreate,
    TaskStatus,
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


class RecognitionTask(Record):
    status: TaskStatus = Field(
        default=TaskStatus.pending, index=True,
        sa_type=DatabaseEnum(TaskStatus, native_enum=False, create_constraint=True),
    )
    progress: int = 0
    updated_at: int = Field(default_factory=lambda: int(time()))
    retry_count: int = 0
    error_code: str | None = None
    error_detail: str | None = None
    confidence: Confidence | None = None


class OCRResult(RecognitionTask, table=True):
    __tablename__ = "ocr_result"

    material_id: ResourceId = Field(foreign_key="material.id", unique=True)
    note_id: ResourceId | None = Field(default=None, foreign_key="note.id", unique=True)
    recognized_text: str | None = None
    corrected_text: str | None = None


class MediaProcessingTask(RecognitionTask, table=True):
    __tablename__ = "media_processing_task"

    link_id: ResourceId = Field(foreign_key="media_link.id", unique=True)


class VideoSegmentSource(Record, table=True):
    __tablename__ = "video_segment_source"

    # ID 与转写片段 ID 一一对应。
    id: ResourceId = Field(primary_key=True, foreign_key="transcript_segment.id")
    link_id: ResourceId = Field(foreign_key="media_link.id", index=True)
    confidence: Confidence | None = None
