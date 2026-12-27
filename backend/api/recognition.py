from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlmodel import Session

from ..database import get_session
from ..models.schemas import ErrorResponse, OCRCorrection, OCRResponse, ResourceId, TaskStatus, VideoTranscriptResponse
from ..services import recognition as service

router = APIRouter(tags=["材料识别"], responses={404: {"model": ErrorResponse}})
DatabaseSession = Annotated[Session, Depends(get_session)]
OCR_ERRORS = {415: {"model": ErrorResponse}}


@router.post("/materials/{material_id}/ocr", status_code=202, responses=OCR_ERRORS, summary="发起或重试图片 OCR")
def start_ocr(material_id: ResourceId, db: DatabaseSession) -> OCRResponse:
    db.execute(text("BEGIN IMMEDIATE"))
    material = service.image_material(db, material_id)
    return service.ocr_response(service.queue_ocr(db, material), material)


@router.get("/materials/{material_id}/ocr", responses=OCR_ERRORS, summary="查询图片 OCR 状态和结果")
def get_ocr(material_id: ResourceId, db: DatabaseSession) -> OCRResponse:
    material = service.image_material(db, material_id)
    return service.ocr_response(service.ocr_task(db, material_id), material)


@router.patch("/materials/{material_id}/ocr", responses=OCR_ERRORS, summary="保存人工校正")
def correct_ocr(material_id: ResourceId, payload: OCRCorrection, db: DatabaseSession) -> OCRResponse:
    db.execute(text("BEGIN IMMEDIATE"))
    material = service.image_material(db, material_id)
    task = service.ocr_task(db, material_id)
    task.corrected_text = payload.corrected_text
    service.save_ocr_note(db, task, material)
    response = service.ocr_response(task, material)
    db.commit()
    return response


@router.post("/media-links/{link_id}/transcribe", status_code=202, summary="发起或重试视频转写")
def start_video(link_id: ResourceId, db: DatabaseSession) -> VideoTranscriptResponse:
    db.execute(text("BEGIN IMMEDIATE"))
    link = service.video_link(db, link_id)
    return service.video_response(db, service.queue_video(db, link), link)


@router.get("/media-links/{link_id}/transcript", summary="查询视频转写状态和分片")
def get_video(link_id: ResourceId, db: DatabaseSession) -> VideoTranscriptResponse:
    link = service.video_link(db, link_id)
    return service.video_response(db, service.video_task(db, link_id), link)


@router.delete(
    "/media-links/{link_id}/transcribe", responses={409: {"model": ErrorResponse}}, summary="取消视频转写",
)
def cancel_video(link_id: ResourceId, db: DatabaseSession) -> VideoTranscriptResponse:
    db.execute(text("BEGIN IMMEDIATE"))
    link = service.video_link(db, link_id)
    task = service.video_task(db, link_id)
    if task.status == TaskStatus.completed:
        raise service.fail_request(409, "TASK_ALREADY_COMPLETED", "视频转写已完成。")
    if task.status in service.ACTIVE:
        service.mark_failed(task, "TASK_CANCELLED", "视频转写已取消，可重新发起。")
    response = service.video_response(db, task, link)
    db.commit()
    return response
