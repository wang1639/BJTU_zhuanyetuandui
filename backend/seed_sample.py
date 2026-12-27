from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlmodel import Session

from .database import DATABASE_PATH, engine, init_db
from .models import ClassSession, Course, KnowledgePoint, Material, Note, Slide, TranscriptSegment
from .models.schemas import (
    ClassSessionCreate, ClueEvidenceCreate, CourseCreate, KnowledgePointCreate,
    MaterialCreate, NoteCreate, ResourceId, SlideCreate, Text, TranscriptSegmentCreate,
)
from .services.review_clues import publish_rule_clue

SAMPLE_PATH = DATABASE_PATH.parent / "sample" / "binary_tree.json"


class ClueCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: ResourceId
    session_id: ResourceId
    knowledge_point_id: ResourceId
    review_terms: list[Text] = Field(default_factory=list)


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


def import_sample(db_engine: Engine = engine, sample_path: Path = SAMPLE_PATH) -> int:
    """导入课堂样例、生成线索并返回新增记录数。"""
    data = SampleData.model_validate_json(sample_path.read_text(encoding="utf-8"))
    candidate_ids = {candidate.id for candidate in data.clue_candidates}
    links_by_clue: dict[str, list[ClueEvidenceCreate]] = defaultdict(list)
    for link in data.clue_evidence:
        if link.clue_id not in candidate_ids:
            raise ValueError(f"样例证据缺少对应的线索模板（{link.id}）")
        links_by_clue[link.clue_id].append(link)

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

        for candidate in data.clue_candidates:
            inserted += publish_rule_clue(
                db,
                clue_id=candidate.id,
                session_id=candidate.session_id,
                knowledge_point_id=candidate.knowledge_point_id,
                links=links_by_clue[candidate.id],
                review_terms=candidate.review_terms,
            )
        db.commit()

    return inserted


def main() -> None:
    parser = ArgumentParser(description="导入课堂样例并生成复习线索")
    parser.add_argument("sample_path", nargs="?", type=Path, default=SAMPLE_PATH, help="课堂样例 JSON 路径")
    args = parser.parse_args()
    try:
        count = import_sample(sample_path=args.sample_path)
        print(f"样例导入完成，新增 {count} 条记录。数据库位于 {DATABASE_PATH}")
    except OSError as exc:
        parser.exit(1, f"无法读取样例或创建数据库：{exc}\n")
    except ValidationError as exc:
        parser.exit(1, f"样例 JSON 校验失败：{exc}\n")
    except ValueError as exc:
        parser.exit(1, f"样例数据关联无效：{exc}\n")
    except IntegrityError:
        parser.exit(1, "样例与已有数据冲突，或包含无效的数据引用。\n")
    except OperationalError:
        parser.exit(1, f"无法写入样例数据库：{DATABASE_PATH}\n")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
