from datetime import date as CalendarDate
from enum import StrEnum
from time import time
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import BeforeValidator, ConfigDict, Field as SchemaField
from pydantic import HttpUrl, StringConstraints, TypeAdapter, field_validator, model_validator
from sqlalchemy import Enum as DatabaseEnum
from sqlmodel import Field, SQLModel


class ReviewStatus(StrEnum):
    pending = "pending"
    confirmed = "confirmed"
    ignored = "ignored"
    modified = "modified"
    completed = "completed"


class EvidenceType(StrEnum):
    transcript = "transcript"
    slide = "slide"
    note = "note"
    question_mark = "question_mark"


class MaterialType(StrEnum):
    audio = "audio"
    transcript = "transcript"
    slide = "slide"
    note = "note"


class MaterialStatus(StrEnum):
    pending = "pending"
    completed = "completed"


class MediaLinkKind(StrEnum):
    video = "video"


class TaskStatus(StrEnum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"


ResourceId = Annotated[str, StringConstraints(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
MediaUrl = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2048, pattern=r"^https?://")]
http_url_adapter = TypeAdapter(HttpUrl)
Seconds = Annotated[float, SchemaField(strict=True, ge=0, allow_inf_nan=False)]
Count = Annotated[int, SchemaField(strict=True, ge=0)]
Page = Annotated[int, SchemaField(strict=True, ge=1)]
Confidence = Annotated[float, SchemaField(strict=True, ge=0, le=1)]


def blank_to_none(value: object) -> object:
    return None if isinstance(value, str) and not value.strip() else value


OptionalNoteText = Annotated[Text | None, BeforeValidator(blank_to_none)]


class Schema(SQLModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class Record(Schema):
    id: ResourceId = Field(primary_key=True)


class TimeRange(Schema):
    start_time: Seconds | None = None
    end_time: Seconds | None = None

    @model_validator(mode="after")
    def validate_range(self) -> Self:
        start, end = self.start_time, self.end_time
        if (start is None) != (end is None) or (start is not None and end < start):
            raise ValueError("起止时间须同时给出且结束时间不得早于开始时间")
        return self


class CourseUpdate(Schema):
    name: Text
    course_code: Text = Field(unique=True)


class CourseCreateRequest(Schema):
    name: Text
    course_code: Text | None = None


class CourseCreate(CourseUpdate, Record):
    pass


class CourseResponse(CourseCreate):
    session_count: Count


class ClassSessionUpdate(Schema):
    title: Text
    date: CalendarDate

    @field_validator("date", mode="before")
    @classmethod
    def validate_calendar_date(cls, value: object) -> CalendarDate:
        if type(value) is CalendarDate:
            return value
        if isinstance(value, str):
            try:
                date = CalendarDate.fromisoformat(value)
            except ValueError:
                pass
            else:
                if value == date.isoformat():
                    return date
        raise ValueError("课次日期须使用 YYYY-MM-DD 格式")


class ClassSessionCreate(ClassSessionUpdate, Record):
    course_id: ResourceId = Field(foreign_key="course.id", index=True)


class ClassSessionResponse(ClassSessionUpdate, Record):
    material_status: MaterialStatus


class MaterialUpdate(Schema):
    filename: Text
    storage_path: Text
    status: MaterialStatus = Field(
        default=MaterialStatus.pending,
        sa_type=DatabaseEnum(MaterialStatus, native_enum=False, create_constraint=True),
    )


class MaterialCreate(MaterialUpdate, Record):
    session_id: ResourceId = Field(foreign_key="class_session.id", index=True)
    type: MaterialType = Field(
        sa_type=DatabaseEnum(MaterialType, native_enum=False, create_constraint=True),
    )


class MaterialResponse(Schema):
    material_id: ResourceId = SchemaField(validation_alias="id", alias_priority=1)
    type: MaterialType
    filename: Text
    status: MaterialStatus

    model_config = ConfigDict(populate_by_name=True)


class MaterialListItem(MaterialResponse):
    file_url: Text | None = None
    caption: Text | None = None


class MediaLinkUpdate(Schema):
    kind: MediaLinkKind
    title: Text
    url: MediaUrl

    @field_validator("url")
    @classmethod
    def validate_media_url(cls, value: str) -> str:
        if "\\" in value or any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError("视频链接含有无效字符")
        parsed = urlsplit(value)
        if not parsed.hostname:
            raise ValueError("视频链接须包含有效主机名")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("视频链接不得包含登录凭据")
        http_url_adapter.validate_python(value)
        # 保留用户提交的 URL，避免改变带签名链接的路径和查询参数。
        return value


class MediaLinkCreate(MediaLinkUpdate, Record):
    session_id: ResourceId = Field(foreign_key="class_session.id", index=True)


class MediaLinkResponse(MediaLinkCreate):
    pass


class TranscriptSegmentUpdate(TimeRange):
    text: Text


class TranscriptSegmentCreate(TranscriptSegmentUpdate, Record):
    material_id: ResourceId = Field(foreign_key="material.id", index=True)


class TranscriptSegmentResponse(TranscriptSegmentCreate):
    pass


class RecognitionSegment(TranscriptSegmentUpdate):
    start_time: Seconds
    end_time: Seconds
    confidence: Confidence | None = None


class VideoTranscriptSegment(RecognitionSegment, Record):
    material_id: ResourceId
    needs_review: bool


class SlideUpdate(Schema):
    page: Page
    file_url: Text
    text: Text | None = None


class SlideCreate(SlideUpdate, Record):
    material_id: ResourceId = Field(foreign_key="material.id", index=True)


class SlideResponse(SlideCreate):
    pass


class NoteUpdate(Schema):
    text: OptionalNoteText = None
    timestamp: Seconds | None = None
    is_question_mark: bool = False

    @model_validator(mode="after")
    def validate_question_mark(self) -> Self:
        if self.is_question_mark and self.text is None:
            raise ValueError("疑问标记需要非空文本")
        return self


class NoteCreate(NoteUpdate, Record):
    material_id: ResourceId = Field(foreign_key="material.id", index=True)


class NoteResponse(NoteCreate):
    pass


class KnowledgePointUpdate(Schema):
    name: Text
    chapter_id: ResourceId | None = Field(default=None, index=True)


class KnowledgePointCreate(KnowledgePointUpdate, Record):
    course_id: ResourceId = Field(foreign_key="course.id", index=True)


class KnowledgePointResponse(KnowledgePointCreate):
    pass


class ReviewClueUpdate(Schema):
    prompt: Text
    trigger_reason: Text
    confidence: Confidence | None = None


class ReviewClueCreate(ReviewClueUpdate, Record):
    session_id: ResourceId = Field(foreign_key="class_session.id", index=True)
    knowledge_point_id: ResourceId = Field(foreign_key="knowledge_point.id", index=True)
    status: ReviewStatus = Field(
        default=ReviewStatus.pending,
        index=True,
        sa_type=DatabaseEnum(ReviewStatus, native_enum=False, create_constraint=True),
    )


class ClueEvidenceUpdate(Schema):
    type: EvidenceType = Field(
        sa_type=DatabaseEnum(EvidenceType, native_enum=False, create_constraint=True),
    )
    transcript_segment_id: ResourceId | None = Field(
        default=None, foreign_key="transcript_segment.id", index=True,
    )
    slide_id: ResourceId | None = Field(default=None, foreign_key="slide.id", index=True)
    note_id: ResourceId | None = Field(default=None, foreign_key="note.id", index=True)

    @model_validator(mode="after")
    def validate_source(self) -> Self:
        match self.type:
            case EvidenceType.transcript:
                expected = (True, False, False)
            case EvidenceType.slide:
                expected = (False, True, False)
            case EvidenceType.note | EvidenceType.question_mark:
                expected = (False, False, True)
        actual = (self.transcript_segment_id is not None, self.slide_id is not None, self.note_id is not None)
        if actual != expected:
            raise ValueError("证据必须关联一个与 type 匹配的来源")
        return self


class ClueEvidenceCreate(ClueEvidenceUpdate, Record):
    clue_id: ResourceId = Field(foreign_key="review_clue.id", index=True)


class ClueEvidenceResponse(ClueEvidenceCreate):
    pass


class ReviewCluePatch(Schema):
    status: ReviewStatus = Field(
        sa_type=DatabaseEnum(ReviewStatus, native_enum=False, create_constraint=True),
    )
    student_answer: Text | None = None
    modified_text: Text | None = None

    @model_validator(mode="after")
    def validate_modified_text(self) -> Self:
        if self.status == ReviewStatus.modified and self.modified_text is None:
            raise ValueError("modified 状态需要非空 modified_text")
        return self


class ReviewActionUpdate(ReviewCluePatch):
    pass


class ReviewActionCreate(ReviewActionUpdate, Record):
    clue_id: ResourceId = Field(foreign_key="review_clue.id", index=True)
    created_at: Count = Field(default_factory=lambda: int(time()))


class ReviewActionResponse(ReviewActionCreate):
    pass


class TranscriptEvidence(TimeRange):
    type: Literal[EvidenceType.transcript]
    start_time: Seconds | None
    end_time: Seconds | None
    text: Text
    media_link_id: ResourceId | None = None
    video_url: MediaUrl | None = None
    confidence: Confidence | None = None
    needs_review: bool = False


class SlideEvidence(Schema):
    type: Literal[EvidenceType.slide]
    page: Page
    file_url: Text
    text: Text | None = None


class NoteEvidence(Schema):
    type: Literal[EvidenceType.note]
    text: Text
    material_id: ResourceId | None = None
    image_url: Text | None = None
    confidence: Confidence | None = None
    needs_review: bool = False
    corrected: bool = False


class QuestionMarkEvidence(Schema):
    type: Literal[EvidenceType.question_mark]
    timestamp: Seconds | None
    text: Text


Evidence = Annotated[
    TranscriptEvidence | SlideEvidence | NoteEvidence | QuestionMarkEvidence,
    SchemaField(discriminator="type"),
]


class EvidenceSummary(Schema):
    transcript: Count
    slide: Count
    note: Count
    question_mark: Count


class ReviewClueListItem(Record):
    clue: Text
    reason: Text
    status: ReviewStatus
    evidence_summary: EvidenceSummary


class ReviewClueResponse(Record):
    knowledge_point: Text
    prompt: Text
    reason: Text
    status: ReviewStatus
    confidence: Confidence | None
    student_answer: Text | None
    modified_text: Text | None
    evidence: list[Evidence] = SchemaField(min_length=1)


class TimelineItem(TimeRange):
    start_time: Seconds | None
    end_time: Seconds | None
    transcript: Text | None
    slide_id: ResourceId | None
    page: Page | None
    note_excerpt: Text | None
    question_mark: Text | None
    slide_text: Text | None = None
    knowledge_point_ids: list[ResourceId]
    material_id: ResourceId | None = None
    image_url: Text | None = None
    media_link_id: ResourceId | None = None
    video_url: MediaUrl | None = None
    confidence: Confidence | None = None
    needs_review: bool = False
    corrected: bool = False

    @model_validator(mode="after")
    def validate_slide(self) -> Self:
        if (self.slide_id is None) != (self.page is None):
            raise ValueError("slide_id 和 page 须同时有值或同时为空")
        return self


class TimelineResponse(Schema):
    timeline_items: list[TimelineItem]


class ReanalysisResponse(Schema):
    reparsed_materials: int
    slides: int
    notes: int
    clues_created: int
    clues_removed: int


class KnowledgeGraphNode(Schema):
    id: Text
    label: Text
    kind: Literal["root", "group", "concept", "detail"]
    description: Text
    pages: list[int] = []
    level: int
    order: int
    knowledge_point_id: ResourceId | None = None
    clue_kind: Literal["gap", "recognition"] | None = None


class KnowledgeGraphEdge(Schema):
    source: Text
    target: Text
    relation: Text


class KnowledgeGraphResponse(Schema):
    nodes: list[KnowledgeGraphNode]
    edges: list[KnowledgeGraphEdge]
    slide_count: int = 0
    source_name: Text | None = None


class ErrorResponse(Schema):
    detail: Text
    code: Text


class TaskResponse(Schema):
    task_id: ResourceId
    status: TaskStatus
    progress: Annotated[int, SchemaField(ge=0, le=100)]
    retry_count: Count
    updated_at: Count
    error: ErrorResponse | None
    needs_review: bool
    confidence: Confidence | None


class OCRResponse(TaskResponse):
    material_id: ResourceId
    image_url: Text | None
    recognized_text: Text | None
    corrected_text: Text | None


class OCRCorrection(Schema):
    corrected_text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50_000)]


class VideoTranscriptResponse(TaskResponse):
    link_id: ResourceId
    video_url: MediaUrl
    segments: list[VideoTranscriptSegment]
