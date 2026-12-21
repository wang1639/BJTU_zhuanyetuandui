from collections.abc import Sequence

from ..models.schemas import Evidence, NoteEvidence, QuestionMarkEvidence, ReviewClueCreate, TranscriptEvidence


def generate_clue(
    *,
    clue_id: str,
    session_id: str,
    knowledge_point_id: str,
    knowledge_point_name: str,
    evidence: Sequence[Evidence],
    review_terms: Sequence[str] = (),
) -> ReviewClueCreate | None:
    """根据已经对齐并核验的来源生成建议复核线索。"""
    if not evidence:
        return None

    question = next((item for item in evidence if isinstance(item, QuestionMarkEvidence)), None)
    transcripts = [item.text.casefold() for item in evidence if isinstance(item, TranscriptEvidence)]
    notes = [item.text.casefold() for item in evidence if isinstance(item, NoteEvidence)]
    missed_term = next((
        term for term in review_terms
        if any(term.casefold() in text for text in transcripts)
        and not any(term.casefold() in text for text in notes)
    ), None)
    if question is not None:
        prompt = f"请用自己的话回答「{question.text}」"
        reason = f"「{knowledge_point_name}」关联了学生记录的疑问。"
    elif missed_term is not None:
        prompt = f"请回忆「{knowledge_point_name}」中关于「{missed_term}」的讲解，并补写要点。"
        reason = f"关联的课堂转写提到了「{missed_term}」，关联笔记中未找到该关键词。"
    else:
        prompt = f"请回忆「{knowledge_point_name}」的核心要点，再对照课堂材料。"
        reason = f"「{knowledge_point_name}」关联了可复查的课堂材料。"

    return ReviewClueCreate(
        id=clue_id,
        session_id=session_id,
        knowledge_point_id=knowledge_point_id,
        prompt=prompt,
        trigger_reason=reason,
    )
