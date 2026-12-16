from collections.abc import Collection

from ..models.schemas import EvidenceType, ReviewClueCreate


def generate_mock_clue(
    *,
    clue_id: str,
    session_id: str,
    knowledge_point_id: str,
    knowledge_point_name: str,
    usable_evidence_types: Collection[EvidenceType],
) -> ReviewClueCreate:
    """用调用方已核验的证据类型生成候选线索。"""
    if not usable_evidence_types:
        prompt = f"请核对「{knowledge_point_name}」的复习提示。"
        reason = "需人工核对：当前缺少可用的课堂证据。"
    elif EvidenceType.question_mark in usable_evidence_types:
        prompt = f"请用自己的话回答「{knowledge_point_name}」的疑问。"
        reason = "模拟规则：该知识点关联了学生的疑问标记。"
    else:
        prompt = f"请回忆「{knowledge_point_name}」的核心要点，再对照课堂材料。"
        reason = "模拟规则：该知识点关联了可复查的课堂材料。"

    return ReviewClueCreate(
        id=clue_id,
        session_id=session_id,
        knowledge_point_id=knowledge_point_id,
        prompt=prompt,
        trigger_reason=reason,
    )
