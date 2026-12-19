from collections import defaultdict
from pathlib import Path

from pydantic import BaseModel, ConfigDict
from sqlalchemy import Engine, text
from sqlmodel import Session

from .algorithms.review_clues import generate_mock_clue
from .database import DATABASE_PATH, engine, init_db
from .models import ClassSession, ClueEvidence, Course, KnowledgePoint, Material, Note, ReviewClue, Slide, TranscriptSegment
from .models.schemas import (
    ClassSessionCreate, ClueEvidenceCreate, CourseCreate, EvidenceType, KnowledgePointCreate,
    MaterialCreate, MaterialStatus, NoteCreate, ResourceId, SlideCreate, TranscriptSegmentCreate,
)
from .services.review_clues import build_evidence

SAMPLE_PATH = DATABASE_PATH.parent / "sample" / "binary_tree.json"


class ClueCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: ResourceId
    session_id: ResourceId
    knowledge_point_id: ResourceId


class SampleData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    course: CourseCreate
    session: ClassSessionCreate
    materials: list[MaterialCreate]
    transcript_segments: list[TranscriptSegmentCreate]
    slides: list[SlideCreate]
    notes: list[NoteCreate]
    knowledge_points: list[KnowledgePointCreate]
    clue_candidates: list[ClueCandidate]
    clue_evidence: list[ClueEvidenceCreate]


def evidence_types_by_clue(db: Session, data: SampleData) -> dict[str, set[EvidenceType]]:
    candidates = {candidate.id: candidate for candidate in data.clue_candidates}
    types: dict[str, set[EvidenceType]] = defaultdict(set)
    for link in data.clue_evidence:
        candidate = candidates.get(link.clue_id)
        segment = db.get(TranscriptSegment, link.transcript_segment_id) if link.transcript_segment_id else None
        slide = db.get(Slide, link.slide_id) if link.slide_id else None
        note = db.get(Note, link.note_id) if link.note_id else None
        source = segment or slide or note
        material = db.get(Material, source.material_id) if source else None
        if (
            candidate is None
            or material is None
            or material.session_id != candidate.session_id
            or material.status != MaterialStatus.completed
            or build_evidence(link.type, material.type, segment, slide, note) is None
        ):
            raise ValueError(f"样例证据不可用（{link.id}）")
        types[link.clue_id].add(link.type)
    return types


def import_sample(db_engine: Engine = engine, sample_path: Path = SAMPLE_PATH) -> int:
    """导入样例并返回新增记录数。已有主键保留原记录。"""
    data = SampleData.model_validate_json(sample_path.read_text(encoding="utf-8"))
    init_db(db_engine)
    inserted = 0

    with Session(db_engine) as db:
        db.execute(text("BEGIN IMMEDIATE"))
        batches = (
            (Course, [data.course]),
            (ClassSession, [data.session]),
            (Material, data.materials),
            (TranscriptSegment, data.transcript_segments),
            (Slide, data.slides),
            (Note, data.notes),
            (KnowledgePoint, data.knowledge_points),
        )
        for table, records in batches:
            for record in records:
                if db.get(table, record.id) is None:
                    db.add(table.model_validate(record))
                    inserted += 1
            db.flush()

        evidence_types = evidence_types_by_clue(db, data)
        for candidate in data.clue_candidates:
            lesson = db.get(ClassSession, candidate.session_id)
            point = db.get(KnowledgePoint, candidate.knowledge_point_id)
            if lesson is None or point is None or lesson.course_id != point.course_id:
                raise ValueError(f"样例线索的知识点与课次不匹配（{candidate.id}）")

            existing = db.get(ReviewClue, candidate.id)
            if existing is not None:
                if (existing.session_id, existing.knowledge_point_id) != (lesson.id, point.id):
                    raise ValueError(f"样例线索 ID 与已有线索冲突（{candidate.id}）")
                continue

            clue = generate_mock_clue(
                clue_id=candidate.id,
                session_id=lesson.id,
                knowledge_point_id=point.id,
                knowledge_point_name=point.name,
                usable_evidence_types=evidence_types.get(candidate.id, ()),
            )
            db.add(ReviewClue.model_validate(clue))
            inserted += 1
        db.flush()

        for link in data.clue_evidence:
            if db.get(ClueEvidence, link.id) is None:
                db.add(ClueEvidence.model_validate(link))
                inserted += 1
        db.commit()

    return inserted


def main() -> None:
    try:
        count = import_sample()
        print(f"样例导入完成，新增 {count} 条记录。数据库位于 {DATABASE_PATH}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
