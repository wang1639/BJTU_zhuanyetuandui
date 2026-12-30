from hashlib import sha256

from sqlmodel import Session, select

from ..algorithms.review_clues import generate_clue
from ..models import (
    ClassSession,
    ClueEvidence,
    KnowledgePoint,
    Material,
    MediaLink,
    Note,
    ReviewClue,
    TranscriptSegment,
    VideoSegmentSource,
)
from ..models.schemas import EvidenceType, MaterialStatus, MaterialType
from .review_clues import build_evidence, video_source


def normalize_text(value: str) -> str:
    return "".join(value.casefold().split())


def refresh_note_gap_clues(db: Session, session_id: str) -> int:
    """对已有知识点比较课堂转写与学生笔记，为缺失知识点生成建议复核线索。"""
    lesson = db.get(ClassSession, session_id)
    if lesson is None:
        return 0
    points = db.exec(
        select(KnowledgePoint).where(KnowledgePoint.course_id == lesson.course_id)
    ).all()
    if not points:
        return 0

    existing_points = set(db.exec(
        select(ReviewClue.knowledge_point_id).where(ReviewClue.session_id == session_id)
    ).all())
    note_rows = db.exec(
        select(Note, Material)
        .join(Material, Material.id == Note.material_id)
        .where(
            Material.session_id == session_id,
            Material.type == MaterialType.note,
            Material.status == MaterialStatus.completed,
            Note.text.is_not(None),
            Note.is_question_mark == False,  # noqa: E712
        )
    ).all()
    note_text = normalize_text(" ".join(note.text or "" for note, _ in note_rows))
    transcripts = db.exec(
        select(TranscriptSegment, Material, VideoSegmentSource, MediaLink)
        .join(Material, Material.id == TranscriptSegment.material_id)
        .outerjoin(VideoSegmentSource, VideoSegmentSource.id == TranscriptSegment.id)
        .outerjoin(MediaLink, MediaLink.id == VideoSegmentSource.link_id)
        .where(
            Material.session_id == session_id,
            Material.type == MaterialType.transcript,
            Material.status == MaterialStatus.completed,
        )
        .order_by(TranscriptSegment.start_time, TranscriptSegment.id)
    ).all()

    created = 0
    for point in points:
        if point.id in existing_points:
            continue
        term = normalize_text(point.name)
        if not term or term in note_text:
            continue
        match = next(
            (
                (segment, material, source, link)
                for segment, material, source, link in transcripts
                if term in normalize_text(segment.text)
            ),
            None,
        )
        if match is None:
            continue
        segment, material, source, link = match
        extra = video_source(source, link) if source and link else None
        evidence = build_evidence(
            EvidenceType.transcript, material, segment, None, None, extra,
        )
        if evidence is None:
            continue
        digest = sha256(f"{session_id}/{point.id}".encode()).hexdigest()[:32]
        clue_id = f"gap-{digest}"
        if db.get(ReviewClue, clue_id) is not None:
            continue
        generated = generate_clue(
            clue_id=clue_id,
            session_id=session_id,
            knowledge_point_id=point.id,
            knowledge_point_name=point.name,
            evidence=[evidence],
        )
        if generated is None:
            continue
        generated.trigger_reason = f"课堂转写提到了「{point.name}」，但当前笔记中没有找到相关内容。"
        generated.confidence = None
        db.add(ReviewClue.model_validate(generated))
        db.flush()
        db.add(ClueEvidence(
            id=f"gap-evidence-{digest}",
            clue_id=clue_id,
            type=EvidenceType.transcript,
            transcript_segment_id=segment.id,
        ))
        created += 1
    return created
