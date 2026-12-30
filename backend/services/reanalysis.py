import logging
from pathlib import Path
from uuid import uuid4

from sqlalchemy import or_
from sqlmodel import Session, select

from ..models import (
    ClueEvidence,
    Material,
    MediaLink,
    Note,
    OCRResult,
    ReviewAction,
    ReviewClue,
    TranscriptSegment,
    VideoSegmentSource,
)
from ..models.schemas import (
    MaterialStatus,
    MaterialType,
    NoteCreate,
    ReanalysisResponse,
    TaskStatus,
)
from .materials import material_path
from .note_gaps import refresh_note_gap_clues
from .review_clues import publish_recognition_clues
from .slides import parse_pdf_material

logger = logging.getLogger(__name__)


def _remove_unreviewed_generated_clues(db: Session, session_id: str) -> int:
    clues = db.exec(
        select(ReviewClue).where(
            ReviewClue.session_id == session_id,
            or_(
                ReviewClue.id.startswith("recognition-"),
                ReviewClue.id.startswith("gap-"),
            ),
        )
    ).all()
    if not clues:
        return 0
    clue_ids = [clue.id for clue in clues]
    reviewed_ids = set(db.exec(
        select(ReviewAction.clue_id).where(ReviewAction.clue_id.in_(clue_ids))
    ).all())
    removed = 0
    for clue in clues:
        if clue.id in reviewed_ids:
            continue
        evidence = db.exec(select(ClueEvidence).where(ClueEvidence.clue_id == clue.id)).all()
        for item in evidence:
            db.delete(item)
        db.flush()
        db.delete(clue)
        removed += 1
    db.flush()
    return removed


def _refresh_text_note(db: Session, material: Material) -> bool:
    path = material_path(material)
    if not path.is_file() or path.suffix.lower() != Path(material.filename).suffix.lower():
        return False
    try:
        text = path.read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeDecodeError):
        return False
    if not text:
        return False
    notes = db.exec(
        select(Note).where(Note.material_id == material.id).order_by(Note.id)
    ).all()
    if notes:
        notes[0].text = text
    else:
        db.add(Note.model_validate(NoteCreate(
            id=f"note-{uuid4().hex}",
            material_id=material.id,
            text=text,
        )))
    material.status = MaterialStatus.completed
    db.flush()
    return True


def reanalyze_session(db: Session, session_id: str) -> ReanalysisResponse:
    """复用已有 OCR/转写结果，重解析可读文件并重建自动生成的线索。"""
    removed = _remove_unreviewed_generated_clues(db, session_id)
    baseline_ids = set(db.exec(
        select(ReviewClue.id).where(ReviewClue.session_id == session_id)
    ).all())

    materials = db.exec(select(Material).where(Material.session_id == session_id)).all()
    reparsed = 0
    slides_count = 0
    for material in materials:
        suffix = Path(material.filename).suffix.lower()
        if material.type == MaterialType.slide and suffix == ".pdf":
            path = material_path(material)
            if not path.is_file() or path.suffix.lower() != suffix:
                continue
            try:
                slides_count += parse_pdf_material(db, material, force=True)
                reparsed += 1
            except Exception:
                logger.exception("重新解析 PDF 失败 material_id=%s", material.id)
        elif material.type == MaterialType.note and suffix in {".txt", ".md"}:
            if _refresh_text_note(db, material):
                reparsed += 1
    db.flush()

    refresh_note_gap_clues(db, session_id)
    ocr_rows = db.exec(
        select(OCRResult, Material)
        .join(Material, Material.id == OCRResult.material_id)
        .where(
            Material.session_id == session_id,
            Material.type == MaterialType.note,
            Material.status == MaterialStatus.completed,
            OCRResult.status == TaskStatus.completed,
        )
    ).all()
    for task, material in ocr_rows:
        note = db.get(Note, task.note_id) if task.note_id else None
        if note is not None:
            publish_recognition_clues(db, material, [note], task, skip_existing_points=True)

    video_materials = db.exec(
        select(Material)
        .join(TranscriptSegment, TranscriptSegment.material_id == Material.id)
        .join(VideoSegmentSource, VideoSegmentSource.id == TranscriptSegment.id)
        .where(
            Material.session_id == session_id,
            Material.type == MaterialType.transcript,
            Material.status == MaterialStatus.completed,
        )
        .distinct()
    ).all()
    for material in video_materials:
        segments = db.exec(
            select(TranscriptSegment)
            .where(TranscriptSegment.material_id == material.id)
            .order_by(TranscriptSegment.start_time, TranscriptSegment.id)
        ).all()
        if not segments:
            continue
        source = db.get(VideoSegmentSource, segments[0].id)
        link = db.get(MediaLink, source.link_id) if source else None
        if link is not None:
            publish_recognition_clues(
                db, material, segments, video_link=link, skip_existing_points=True,
            )

    db.flush()
    final_ids = set(db.exec(
        select(ReviewClue.id).where(ReviewClue.session_id == session_id)
    ).all())
    notes_count = len(db.exec(
        select(Note)
        .join(Material, Material.id == Note.material_id)
        .where(
            Material.session_id == session_id,
            Material.status == MaterialStatus.completed,
        )
    ).all())
    db.commit()
    return ReanalysisResponse(
        reparsed_materials=reparsed,
        slides=slides_count,
        notes=notes_count,
        clues_created=len(final_ids - baseline_ids),
        clues_removed=removed,
    )
