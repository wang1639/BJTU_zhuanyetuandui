from collections import Counter
from hashlib import sha256
from uuid import uuid4

from sqlalchemy import func, literal_column, text
from sqlmodel import Session, select

from ..algorithms.review_clues import generate_clue
from ..models import (
    ClassSession, ClueEvidence, KnowledgePoint, Material, MediaLink, Note, OCRResult,
    ReviewAction, ReviewClue, Slide, TranscriptSegment, VideoSegmentSource,
)
from ..models.schemas import (
    ClueEvidenceCreate,
    Evidence,
    EvidenceSummary,
    EvidenceType,
    MaterialStatus,
    MaterialType,
    NoteEvidence,
    QuestionMarkEvidence,
    ReviewActionCreate,
    ReviewClueListItem,
    ReviewCluePatch,
    ReviewClueResponse,
    ReviewStatus,
    SlideEvidence,
    TranscriptEvidence,
)
from .materials import material_file_url

LEGACY_RULE_REASONS = {
    "模拟规则：该知识点关联了学生的疑问标记。",
    "模拟规则：该知识点关联了可复查的课堂材料。",
    "需人工核对：当前缺少可用的课堂证据。",
}
REVIEW_THRESHOLD = 0.75


def low_confidence(confidence: float | None) -> bool:
    return confidence is None or confidence < REVIEW_THRESHOLD


def image_source(material: Material, ocr: OCRResult) -> dict:
    return {
        "material_id": material.id, "image_url": material_file_url(material),
        "confidence": ocr.confidence, "needs_review": not ocr.corrected_text and low_confidence(ocr.confidence),
        "corrected": bool(ocr.corrected_text),
    }


def video_source(source: VideoSegmentSource, link: MediaLink) -> dict:
    return {
        "media_link_id": link.id, "video_url": link.url,
        "confidence": source.confidence, "needs_review": low_confidence(source.confidence),
    }


def load_clues(db: Session, *conditions) -> dict[str, tuple[ReviewClue, str, list[Evidence]]]:
    statement = (
        select(ReviewClue, KnowledgePoint.name, ClueEvidence.type, Material, TranscriptSegment, Slide, Note,
               OCRResult, VideoSegmentSource, MediaLink)
        .select_from(ReviewClue)
        .join(ClassSession, ClassSession.id == ReviewClue.session_id)
        .join(KnowledgePoint, KnowledgePoint.id == ReviewClue.knowledge_point_id)
        .join(ClueEvidence, ClueEvidence.clue_id == ReviewClue.id)
        .outerjoin(TranscriptSegment, TranscriptSegment.id == ClueEvidence.transcript_segment_id)
        .outerjoin(Slide, Slide.id == ClueEvidence.slide_id)
        .outerjoin(Note, Note.id == ClueEvidence.note_id)
        .join(Material, Material.id == func.coalesce(TranscriptSegment.material_id, Slide.material_id, Note.material_id))
        .outerjoin(OCRResult, OCRResult.note_id == Note.id)
        .outerjoin(VideoSegmentSource, VideoSegmentSource.id == TranscriptSegment.id)
        .outerjoin(MediaLink, MediaLink.id == VideoSegmentSource.link_id)
        .where(
            KnowledgePoint.course_id == ClassSession.course_id,
            Material.session_id == ClassSession.id,
            Material.status == MaterialStatus.completed,
            *conditions,
        )
        .order_by(ReviewClue.id, ClueEvidence.id)
    )
    clues: dict[str, tuple[ReviewClue, str, list[Evidence]]] = {}
    for clue, point_name, kind, material, segment, slide, note, ocr, source, link in db.exec(statement):
        extra = video_source(source, link) if source and link else image_source(material, ocr) if ocr else {}
        evidence = build_evidence(kind, material, segment, slide, note, extra)
        if evidence is not None:
            if clue.id not in clues:
                clues[clue.id] = (clue, point_name, [])
            clues[clue.id][2].append(evidence)
    return clues


def build_evidence(
    kind: EvidenceType,
    material: Material,
    segment: TranscriptSegment | None,
    slide: Slide | None,
    note: Note | None,
    extra: dict | None = None,
) -> Evidence | None:
    if material.status != MaterialStatus.completed:
        return None
    if kind == EvidenceType.transcript and material.type == MaterialType.transcript and segment and segment.text.strip():
        return TranscriptEvidence(
            type=kind, start_time=segment.start_time, end_time=segment.end_time, text=segment.text, **(extra or {}),
        )
    if kind == EvidenceType.slide and material.type == MaterialType.slide and slide and slide.file_url.strip():
        file_url = slide.file_url
        if file_url.startswith("/files/") and file_url != material_file_url(material):
            return None
        return SlideEvidence(type=kind, page=slide.page, file_url=file_url, text=slide.text)
    if material.type == MaterialType.note and note and note.text and note.text.strip():
        if kind == EvidenceType.question_mark and note.is_question_mark:
            return QuestionMarkEvidence(type=kind, timestamp=note.timestamp, text=note.text)
        if kind == EvidenceType.note and not note.is_question_mark:
            if extra and not extra["image_url"]:
                return None
            return NoteEvidence(type=kind, text=note.text, **(extra or {}))
    return None


def publish_recognition_clues(
    db: Session,
    material: Material,
    records: list[Note] | list[TranscriptSegment],
    ocr: OCRResult | None = None,
    video_link: MediaLink | None = None,
    skip_existing_points: bool = False,
) -> None:
    if ocr is not None and not material_file_url(material):
        return
    lesson = db.get(ClassSession, material.session_id)
    points = db.exec(select(KnowledgePoint).where(KnowledgePoint.course_id == lesson.course_id))
    existing_points = set(db.exec(
        select(ReviewClue.knowledge_point_id).where(ReviewClue.session_id == material.session_id)
    ).all()) if skip_existing_points else set()
    searchable = [(record, "".join(record.text.casefold().split())) for record in records]
    for point in points:
        if point.id in existing_points:
            continue
        term = "".join(point.name.casefold().split())
        if not term:
            continue
        match = next((record for record, content in searchable if term in content), None)
        if match is None:
            continue
        key = sha256(f"{material.id}/{point.id}".encode()).hexdigest()
        clue_id = f"recognition-{key}"
        if db.get(ReviewClue, clue_id) is not None:
            continue
        is_note = isinstance(match, Note)
        description = "图片笔记" if is_note else "视频转写"
        source = None if is_note else db.get(VideoSegmentSource, match.id)
        confidence = ocr.confidence if ocr is not None else source.confidence
        extra = image_source(material, ocr) if ocr is not None else video_source(source, video_link)
        kind = EvidenceType.note if is_note else EvidenceType.transcript
        evidence = build_evidence(kind, material, None if is_note else match, None, match if is_note else None, extra)
        if evidence is None:
            continue
        generated = generate_clue(
            clue_id=clue_id, session_id=material.session_id, knowledge_point_id=point.id,
            knowledge_point_name=point.name, evidence=[evidence],
        )
        generated.trigger_reason = f"{description}关联了「{point.name}」，请对照原始材料复核。"
        generated.confidence = confidence
        db.add(ReviewClue.model_validate(generated))
        db.flush()
        db.add(ClueEvidence(
            id=f"recognition-evidence-{key}", clue_id=clue_id, type=kind,
            note_id=match.id if is_note else None, transcript_segment_id=None if is_note else match.id,
        ))
        if skip_existing_points:
            existing_points.add(point.id)


def publish_rule_clue(
    db: Session,
    *,
    clue_id: str,
    session_id: str,
    knowledge_point_id: str,
    links: list[ClueEvidenceCreate],
    review_terms: list[str],
) -> int:
    """在调用方事务内生成线索并关联证据，返回新增记录数。"""
    lesson = db.get(ClassSession, session_id)
    point = db.get(KnowledgePoint, knowledge_point_id)
    if lesson is None or point is None or point.course_id != lesson.course_id:
        raise ValueError(f"线索的知识点与课次不匹配（{clue_id}）")

    existing = db.get(ReviewClue, clue_id)
    if existing is not None and (existing.session_id, existing.knowledge_point_id) != (session_id, knowledge_point_id):
        raise ValueError(f"线索 ID 与已有线索冲突（{clue_id}）")

    evidence = []
    for link in links:
        segment = db.get(TranscriptSegment, link.transcript_segment_id) if link.transcript_segment_id else None
        slide = db.get(Slide, link.slide_id) if link.slide_id else None
        note = db.get(Note, link.note_id) if link.note_id else None
        source = segment or slide or note
        material = db.get(Material, source.material_id) if source else None
        if link.clue_id != clue_id or material is None or material.session_id != session_id:
            raise ValueError(f"证据与线索的课次不匹配（{link.id}）")
        item = build_evidence(link.type, material, segment, slide, note)
        if item is not None:
            evidence.append((link, item))

    generated = generate_clue(
        clue_id=clue_id,
        session_id=session_id,
        knowledge_point_id=knowledge_point_id,
        knowledge_point_name=point.name,
        evidence=[item for _, item in evidence],
        review_terms=review_terms,
    )
    if generated is None:
        return 0

    inserted = 0
    if existing is None:
        db.add(ReviewClue.model_validate(generated))
        db.flush()
        inserted += 1
    elif existing.trigger_reason in LEGACY_RULE_REASONS:
        existing.prompt = generated.prompt
        existing.trigger_reason = generated.trigger_reason

    for link, _ in evidence:
        saved = db.get(ClueEvidence, link.id)
        if saved is None:
            db.add(ClueEvidence.model_validate(link))
            inserted += 1
        elif saved.model_dump() != link.model_dump():
            raise ValueError(f"证据 ID 与已有记录冲突（{link.id}）")
    return inserted


def list_clues(
    db: Session,
    session_id: str,
    status: ReviewStatus | None,
    knowledge_point_id: str | None,
) -> list[ReviewClueListItem]:
    conditions = [ReviewClue.session_id == session_id]
    if status is not None:
        conditions.append(ReviewClue.status == status)
    if knowledge_point_id is not None:
        conditions.append(ReviewClue.knowledge_point_id == knowledge_point_id)

    result = []
    for clue, _, evidence in load_clues(db, *conditions).values():
        counts = Counter(item.type for item in evidence)
        result.append(ReviewClueListItem(
            id=clue.id,
            clue=clue.prompt,
            reason=clue.trigger_reason,
            status=clue.status,
            evidence_summary=EvidenceSummary(**{kind.value: counts[kind] for kind in EvidenceType}),
        ))
    return result


def latest_action(db: Session, clue_id: str) -> ReviewAction | None:
    # SQLite 的写入顺序可区分同一秒内保存的多条操作。
    statement = (
        select(ReviewAction)
        .where(ReviewAction.clue_id == clue_id)
        .order_by(literal_column("review_action.rowid").desc())
        .limit(1)
    )
    return db.exec(statement).first()


def clue_response(
    clue: ReviewClue,
    point_name: str,
    evidence: list[Evidence],
    action: ReviewAction | None,
) -> ReviewClueResponse:
    return ReviewClueResponse(
        id=clue.id,
        knowledge_point=point_name,
        prompt=clue.prompt,
        reason=clue.trigger_reason,
        status=action.status if action else clue.status,
        confidence=clue.confidence,
        student_answer=action.student_answer if action else None,
        modified_text=action.modified_text if action else None,
        evidence=evidence,
    )


def get_clue(db: Session, clue_id: str) -> ReviewClueResponse | None:
    record = load_clues(db, ReviewClue.id == clue_id).get(clue_id)
    if record is None:
        return None
    return clue_response(*record, latest_action(db, clue_id))


def update_clue(db: Session, clue_id: str, patch: ReviewCluePatch) -> ReviewClueResponse | None:
    # 在读取旧快照前获取 SQLite 写锁，确保并发更新从最新快照合并。
    db.execute(text("BEGIN IMMEDIATE"))
    try:
        record = load_clues(db, ReviewClue.id == clue_id).get(clue_id)
        if record is None:
            db.rollback()
            return None

        clue, point_name, evidence = record
        previous = latest_action(db, clue_id)
        values = {
            "student_answer": previous.student_answer if previous else None,
            "modified_text": previous.modified_text if previous else None,
        }
        values.update(patch.model_dump(exclude_unset=True))
        action = ReviewAction.model_validate(ReviewActionCreate(
            id=f"action-{uuid4().hex}", clue_id=clue_id, **values,
        ))
        clue.status = patch.status
        db.add(action)
        response = clue_response(clue, point_name, evidence, action)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return response
