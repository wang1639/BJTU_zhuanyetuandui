from collections import Counter
from uuid import uuid4

from sqlalchemy import func, literal_column, text
from sqlmodel import Session, select

from ..models import (
    ClassSession, ClueEvidence, KnowledgePoint, Material, Note, ReviewAction, ReviewClue, Slide, TranscriptSegment,
)
from ..models.schemas import (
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


def load_clues(db: Session, *conditions) -> dict[str, tuple[ReviewClue, str, list[Evidence]]]:
    statement = (
        select(ReviewClue, KnowledgePoint.name, ClueEvidence.type, Material.type, TranscriptSegment, Slide, Note)
        .select_from(ReviewClue)
        .join(ClassSession, ClassSession.id == ReviewClue.session_id)
        .join(KnowledgePoint, KnowledgePoint.id == ReviewClue.knowledge_point_id)
        .join(ClueEvidence, ClueEvidence.clue_id == ReviewClue.id)
        .outerjoin(TranscriptSegment, TranscriptSegment.id == ClueEvidence.transcript_segment_id)
        .outerjoin(Slide, Slide.id == ClueEvidence.slide_id)
        .outerjoin(Note, Note.id == ClueEvidence.note_id)
        .join(Material, Material.id == func.coalesce(TranscriptSegment.material_id, Slide.material_id, Note.material_id))
        .where(
            KnowledgePoint.course_id == ClassSession.course_id,
            Material.session_id == ClassSession.id,
            Material.status == MaterialStatus.completed,
            *conditions,
        )
        .order_by(ReviewClue.id, ClueEvidence.id)
    )
    clues: dict[str, tuple[ReviewClue, str, list[Evidence]]] = {}
    for clue, point_name, kind, material_type, segment, slide, note in db.exec(statement):
        evidence = build_evidence(kind, material_type, segment, slide, note)
        if evidence is not None:
            if clue.id not in clues:
                clues[clue.id] = (clue, point_name, [])
            clues[clue.id][2].append(evidence)
    return clues


def build_evidence(
    kind: EvidenceType,
    material_type: MaterialType,
    segment: TranscriptSegment | None,
    slide: Slide | None,
    note: Note | None,
) -> Evidence | None:
    if kind == EvidenceType.transcript and material_type == MaterialType.transcript and segment and segment.text.strip():
        return TranscriptEvidence(type=kind, start_time=segment.start_time, end_time=segment.end_time, text=segment.text)
    if kind == EvidenceType.slide and material_type == MaterialType.slide and slide and slide.file_url.strip():
        return SlideEvidence(type=kind, page=slide.page, file_url=slide.file_url)
    if material_type == MaterialType.note and note and note.text and note.text.strip():
        if kind == EvidenceType.question_mark and note.is_question_mark:
            return QuestionMarkEvidence(type=kind, timestamp=note.timestamp, text=note.text)
        if kind == EvidenceType.note and not note.is_question_mark:
            return NoteEvidence(type=kind, text=note.text)
    return None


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
