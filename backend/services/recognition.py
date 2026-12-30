import logging
from pathlib import Path
from statistics import mean
from threading import Event
from time import monotonic, time
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import Engine, or_, text, update
from sqlmodel import Session, select

from ..extractors import recognition as extractor
from ..extractors.recognition import RecognitionCancelled, RecognitionError
from ..models import Material, MediaLink, MediaProcessingTask, Note, OCRResult, TranscriptSegment, VideoSegmentSource
from ..models.schemas import (
    ErrorResponse, MaterialStatus, MaterialType, OCRResponse, RecognitionSegment, TaskStatus,
    TranscriptSegmentCreate, VideoTranscriptResponse, VideoTranscriptSegment,
)
from ..models.tables import RecognitionTask
from .materials import is_image_extension, material_file_url, material_path
from .note_gaps import refresh_note_gap_clues
from .review_clues import low_confidence, publish_recognition_clues

logger = logging.getLogger(__name__)
ACTIVE = (TaskStatus.pending, TaskStatus.processing)
LEASE_SECONDS = 60


def fail_request(status: int, code: str, detail: str) -> HTTPException:
    return HTTPException(status, detail=ErrorResponse(code=code, detail=detail).model_dump())


def image_material(db: Session, material_id: str) -> Material:
    material = db.get(Material, material_id)
    if material is None:
        raise fail_request(404, "MATERIAL_NOT_FOUND", "材料不存在。")
    if material.type != MaterialType.note or not is_image_extension(Path(material.filename).suffix):
        raise fail_request(415, "OCR_UNSUPPORTED_MATERIAL", "仅图片笔记支持 OCR。")
    return material


def video_link(db: Session, link_id: str) -> MediaLink:
    link = db.get(MediaLink, link_id)
    if link is None:
        raise fail_request(404, "MEDIA_LINK_NOT_FOUND", "视频链接不存在。")
    return link


def ocr_task(db: Session, material_id: str) -> OCRResult:
    task = db.exec(select(OCRResult).where(OCRResult.material_id == material_id)).first()
    if task is None:
        raise fail_request(404, "OCR_NOT_STARTED", "图片尚未创建 OCR 任务。")
    return task


def video_task(db: Session, link_id: str) -> MediaProcessingTask:
    task = db.exec(select(MediaProcessingTask).where(MediaProcessingTask.link_id == link_id)).first()
    if task is None:
        raise fail_request(404, "TRANSCRIPT_NOT_STARTED", "视频尚未创建转写任务。")
    return task


def task_fields(task: RecognitionTask) -> dict:
    error = ErrorResponse(code=task.error_code, detail=task.error_detail) if task.error_code else None
    return {
        "task_id": task.id,
        "status": task.status,
        "progress": task.progress,
        "retry_count": task.retry_count,
        "updated_at": task.updated_at,
        "error": error,
        "confidence": task.confidence,
        "needs_review": task.status == TaskStatus.failed or (
            task.status == TaskStatus.completed and low_confidence(task.confidence)
        ),
    }


def ocr_response(task: OCRResult, material: Material) -> OCRResponse:
    fields = task_fields(task)
    if task.corrected_text and task.status != TaskStatus.failed:
        fields["needs_review"] = False
    return OCRResponse(
        **fields, material_id=material.id, image_url=material_file_url(material),
        recognized_text=task.recognized_text, corrected_text=task.corrected_text,
    )


def video_response(db: Session, task: MediaProcessingTask, link: MediaLink) -> VideoTranscriptResponse:
    rows = db.exec(
        select(TranscriptSegment, VideoSegmentSource).join(VideoSegmentSource)
        .where(VideoSegmentSource.link_id == link.id)
        .order_by(TranscriptSegment.start_time, TranscriptSegment.end_time, TranscriptSegment.id)
    )
    segments = [
        VideoTranscriptSegment(
            id=segment.id, material_id=segment.material_id, text=segment.text,
            start_time=segment.start_time, end_time=segment.end_time, confidence=source.confidence,
            needs_review=low_confidence(source.confidence),
        )
        for segment, source in rows
    ]
    fields = task_fields(task)
    fields["needs_review"] |= any(segment.needs_review for segment in segments)
    return VideoTranscriptResponse(**fields, link_id=link.id, video_url=link.url, segments=segments)


def requeue(task: RecognitionTask) -> None:
    task.status = TaskStatus.pending
    task.progress = 0
    task.retry_count += 1
    task.updated_at = int(time())
    task.error_code = task.error_detail = None


def queue_ocr(db: Session, material: Material) -> OCRResult:
    task = db.exec(select(OCRResult).where(OCRResult.material_id == material.id)).first()
    if task is None:
        task = OCRResult(id=f"ocr-{uuid4().hex}", material_id=material.id)
        db.add(task)
    elif task.status not in ACTIVE:
        requeue(task)
    db.commit()
    return task


def queue_video(db: Session, link: MediaLink) -> MediaProcessingTask:
    task = db.exec(select(MediaProcessingTask).where(MediaProcessingTask.link_id == link.id)).first()
    if task is None:
        task = MediaProcessingTask(id=f"asr-{uuid4().hex}", link_id=link.id)
        db.add(task)
    elif task.status == TaskStatus.failed:
        requeue(task)
    db.commit()
    return task


def mark_failed(task: RecognitionTask, code: str, detail: str) -> None:
    task.status = TaskStatus.failed
    task.error_code = code
    task.error_detail = detail
    task.updated_at = int(time())


def save_ocr_note(db: Session, task: OCRResult, material: Material) -> None:
    content = task.corrected_text or task.recognized_text
    note = db.get(Note, task.note_id) if task.note_id else None
    if note is None:
        note = Note(id=f"recognized-note-{uuid4().hex}", material_id=material.id, text=content)
        db.add(note)
        db.flush()
        task.note_id = note.id
    else:
        note.text = content
    publish_recognition_clues(db, material, [note], task)
    refresh_note_gap_clues(db, material.session_id)


def save_video(
    db: Session, task: MediaProcessingTask, link: MediaLink, result: list[RecognitionSegment],
) -> None:
    material = Material(
        id=f"video-transcript-{task.id}", session_id=link.session_id, type=MaterialType.transcript,
        filename=f"{task.id}.txt", storage_path="-", status=MaterialStatus.completed,
    )
    db.add(material)
    db.flush()
    segments = []
    for index, item in enumerate(result):
        segment = TranscriptSegment.model_validate(TranscriptSegmentCreate(
            id=f"segment-{task.id}-{index:06}", material_id=material.id,
            start_time=item.start_time, end_time=item.end_time, text=item.text,
        ))
        db.add(segment)
        segments.append(segment)
    db.flush()
    for segment, item in zip(segments, result, strict=True):
        db.add(VideoSegmentSource(id=segment.id, link_id=link.id, confidence=item.confidence))
    scores = [item.confidence for item in result if item.confidence is not None]
    task.confidence = mean(scores) if scores else None
    db.flush()
    publish_recognition_clues(db, material, segments, video_link=link)
    refresh_note_gap_clues(db, link.session_id)


def claim_task(engine: Engine) -> tuple[type[RecognitionTask], str, int] | None:
    with Session(engine) as db:
        now = int(time())
        models = (OCRResult, MediaProcessingTask)
        for model in models:
            task_id = db.exec(select(model.id).where(or_(
                model.status == TaskStatus.pending,
                (model.status == TaskStatus.processing) & (model.updated_at < now - LEASE_SECONDS),
            )).limit(1)).first()
            if task_id is not None:
                break
        else:
            return None
        db.rollback()
        db.execute(text("BEGIN IMMEDIATE"))
        pending = []
        for model in models:
            db.execute(update(model).where(
                model.status == TaskStatus.processing, model.updated_at < now - LEASE_SECONDS,
            ).values(
                status=TaskStatus.failed, updated_at=now, error_code="TASK_INTERRUPTED",
                error_detail="识别任务中断，请重试。",
            ))
        for model in models:
            if db.exec(select(model.id).where(model.status == TaskStatus.processing).limit(1)).first() is not None:
                db.commit()
                return None
        for model in models:
            candidate = db.exec(select(model).where(model.status == TaskStatus.pending)
                                .order_by(model.updated_at, model.id).limit(1)).first()
            if candidate is not None:
                pending.append(candidate)
        claimed = None
        if pending:
            task = min(pending, key=lambda candidate: (candidate.updated_at, candidate.id))
            task.status = TaskStatus.processing
            task.progress = 5
            task.updated_at = now
            claimed = type(task), task.id, task.retry_count
        db.commit()
        return claimed


def run_task(engine: Engine, stop: Event, model: type[RecognitionTask], task_id: str, attempt: int) -> None:
    last_check = 0.0
    last_heartbeat = 0.0

    def active_task(db: Session) -> RecognitionTask:
        task = db.get(model, task_id)
        if task is None or task.status != TaskStatus.processing or task.retry_count != attempt:
            raise RecognitionCancelled()
        return task

    def progress(value: int) -> None:
        nonlocal last_heartbeat
        with Session(engine) as db:
            db.execute(text("BEGIN IMMEDIATE"))
            task = active_task(db)
            task.updated_at = int(time())
            task.progress = max(task.progress, value)
            db.commit()
        last_heartbeat = monotonic()

    def check() -> None:
        nonlocal last_check
        if stop.is_set():
            raise RecognitionError("TASK_INTERRUPTED", "服务已停止，任务可重新发起。")
        now = monotonic()
        if now - last_heartbeat > 10:
            progress(5)
        elif now - last_check > 0.5:
            with Session(engine) as db:
                active_task(db)
            last_check = now

    def record_failure(code: str, detail: str) -> None:
        with Session(engine) as db:
            db.execute(text("BEGIN IMMEDIATE"))
            try:
                task = active_task(db)
            except RecognitionCancelled:
                return
            mark_failed(task, code, detail)
            db.commit()

    try:
        with Session(engine) as db:
            task = active_task(db)
            if isinstance(task, OCRResult):
                source = material_path(db.get(Material, task.material_id))
            else:
                source = db.get(MediaLink, task.link_id).url
        check()
        if isinstance(task, OCRResult):
            result = extractor.recognize_image(source, check)
        else:
            result = extractor.transcribe_video(source, check, progress)
        check()
        with Session(engine) as db:
            db.execute(text("BEGIN IMMEDIATE"))
            task = active_task(db)
            if isinstance(task, OCRResult):
                task.recognized_text, task.confidence = result
                save_ocr_note(db, task, db.get(Material, task.material_id))
            else:
                save_video(db, task, db.get(MediaLink, task.link_id), result)
            task.status = TaskStatus.completed
            task.progress = 100
            task.updated_at = int(time())
            db.commit()
    except RecognitionCancelled:
        return
    except RecognitionError as error:
        record_failure(error.code, error.detail)
    except Exception as error:
        logger.error("识别任务失败 task_id=%s error=%s", task_id, type(error).__name__)
        record_failure("RECOGNITION_FAILED", "识别任务处理失败，请重试。")


def worker_loop(engine: Engine, stop: Event) -> None:
    while not stop.is_set():
        try:
            claimed = claim_task(engine)
            if claimed is not None:
                run_task(engine, stop, *claimed)
                continue
        except Exception as error:
            logger.error("识别队列处理失败 error=%s", type(error).__name__)
        stop.wait(0.5)
