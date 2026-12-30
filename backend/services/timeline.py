from collections import defaultdict

from sqlmodel import Session, select

from ..models import (
    ClassSession, ClueEvidence, KnowledgePoint, Material, MediaLink, Note, OCRResult,
    ReviewClue, Slide, TranscriptSegment, VideoSegmentSource,
)
from ..models.schemas import EvidenceType, MaterialStatus, MaterialType, TimelineItem, TimelineResponse
from .review_clues import image_source, video_source


def build_timeline(db: Session, class_session: ClassSession) -> TimelineResponse:
    links = (
        select(ClueEvidence, ReviewClue.knowledge_point_id)
        .join(ReviewClue, ClueEvidence.clue_id == ReviewClue.id)
        .join(KnowledgePoint, ReviewClue.knowledge_point_id == KnowledgePoint.id)
        .where(ReviewClue.session_id == class_session.id, KnowledgePoint.course_id == class_session.course_id)
    )
    point_ids: dict[tuple[EvidenceType, str], set[str]] = defaultdict(set)
    for evidence, knowledge_point_id in db.exec(links):
        source_id = evidence.transcript_segment_id or evidence.slide_id or evidence.note_id
        if source_id is not None:
            point_ids[evidence.type, source_id].add(knowledge_point_id)

    ready_material = (
        Material.session_id == class_session.id,
        Material.status == MaterialStatus.completed,
    )
    transcripts = (
        select(TranscriptSegment, VideoSegmentSource, MediaLink)
        .join(Material, Material.id == TranscriptSegment.material_id)
        .outerjoin(VideoSegmentSource, VideoSegmentSource.id == TranscriptSegment.id)
        .outerjoin(MediaLink, MediaLink.id == VideoSegmentSource.link_id)
        .where(*ready_material, Material.type == MaterialType.transcript)
        .order_by(TranscriptSegment.id)
    )
    slides = (
        select(Slide)
        .join(Material)
        .where(*ready_material, Material.type == MaterialType.slide)
        .order_by(Slide.material_id, Slide.page, Slide.id)
    )
    notes = (
        select(Note, Material, OCRResult)
        .join(Material, Material.id == Note.material_id)
        .outerjoin(OCRResult, OCRResult.note_id == Note.id)
        .where(*ready_material, Material.type == MaterialType.note, Note.text.is_not(None))
        .order_by(Note.id)
    )

    items = [
        TimelineItem(
            start_time=segment.start_time,
            end_time=segment.end_time,
            transcript=segment.text,
            slide_id=None,
            page=None,
            note_excerpt=None,
            question_mark=None,
            knowledge_point_ids=sorted(point_ids[EvidenceType.transcript, segment.id]),
            **(video_source(source, link) if source and link else {}),
        )
        for segment, source, link in db.exec(transcripts)
    ]
    items.extend(
        TimelineItem(
            start_time=None,
            end_time=None,
            transcript=None,
            slide_id=slide.id,
            page=slide.page,
            note_excerpt=None,
            question_mark=None,
            slide_text=slide.text,
            knowledge_point_ids=sorted(point_ids[EvidenceType.slide, slide.id]),
        )
        for slide in db.exec(slides)
    )
    for note, material, ocr in db.exec(notes):
        evidence_type = EvidenceType.question_mark if note.is_question_mark else EvidenceType.note
        items.append(
            TimelineItem(
                start_time=note.timestamp,
                end_time=note.timestamp,
                transcript=None,
                slide_id=None,
                page=None,
                note_excerpt=None if note.is_question_mark else note.text,
                question_mark=note.text if note.is_question_mark else None,
                knowledge_point_ids=sorted(point_ids[evidence_type, note.id]),
                **(image_source(material, ocr) if ocr else {}),
            )
        )

    items.sort(key=lambda item: item.start_time if item.start_time is not None else float("inf"))
    return TimelineResponse(timeline_items=items)
