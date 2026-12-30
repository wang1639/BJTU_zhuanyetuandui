import codecs
import logging
import re
from pathlib import Path
from shutil import copyfileobj
from typing import BinaryIO
from uuid import uuid4
from zipfile import BadZipFile, ZipFile

from fastapi import HTTPException, UploadFile
from sqlalchemy import or_
from sqlmodel import Session, select

from ..database import DATABASE_PATH
from ..models import (
    ClueEvidence,
    Material,
    MediaLink,
    MediaProcessingTask,
    Note,
    OCRResult,
    ReviewAction,
    ReviewClue,
    Slide,
    TranscriptSegment,
    VideoSegmentSource,
)
from ..models.schemas import (
    MaterialCreate,
    MaterialResponse,
    MaterialStatus,
    MaterialType,
    NoteCreate,
    TaskStatus,
)

UPLOAD_DIR = DATABASE_PATH.parent / "uploads"
MAX_FILE_SIZE = 50 * 1024 * 1024
CHUNK_SIZE = 64 * 1024
OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
EXTENSIONS = {
    MaterialType.audio: {".mp3", ".wav", ".m4a"},
    MaterialType.transcript: {".txt", ".srt", ".vtt"},
    MaterialType.slide: {".pdf", ".pptx", ".ppt"},
    MaterialType.note: {".txt", ".md", ".jpg", ".jpeg", ".png", ".webp"},
}
NOTE_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
SRT_HEADER = re.compile(r"\s*[0-9]+\r?\n[0-9]{2,}:[0-9]{2}:[0-9]{2},[0-9]{3}[ \t]+-->")
logger = logging.getLogger(__name__)


def validate_text(file: BinaryIO, extension: str) -> bool:
    decoder = codecs.getincrementaldecoder("utf-8-sig")()
    try:
        first_chunk = decoder.decode(file.read(CHUNK_SIZE))
        if extension == ".srt" and not SRT_HEADER.match(first_chunk):
            return False
        if extension == ".vtt" and not re.match(r"^WEBVTT(?:[ \t\r\n]|$)", first_chunk):
            return False
        if "\x00" in first_chunk:
            return False
        while chunk := file.read(CHUNK_SIZE):
            if "\x00" in decoder.decode(chunk):
                return False
        decoder.decode(b"", final=True)
    except UnicodeDecodeError:
        return False
    return True


def is_image_extension(extension: str) -> bool:
    return extension.lower() in NOTE_IMAGE_EXTENSIONS


def has_expected_format(file: BinaryIO, extension: str) -> bool:
    if extension in {".txt", ".md", ".srt", ".vtt"}:
        return validate_text(file, extension)
    if extension in NOTE_IMAGE_EXTENSIONS:
        header = file.read(12)
        if extension in {".jpg", ".jpeg"}:
            return header.startswith(b"\xff\xd8\xff")
        if extension == ".png":
            return header.startswith(b"\x89PNG\r\n\x1a\n")
        return header.startswith(b"RIFF") and header[8:12] == b"WEBP"
    if extension == ".pptx":
        try:
            with ZipFile(file) as archive:
                archive.getinfo("[Content_Types].xml")
                archive.getinfo("ppt/presentation.xml")
        except BadZipFile:
            file.seek(0)
            if file.read(4) == b"PK\x03\x04":
                raise HTTPException(400, detail={"detail": "PPTX 文件损坏", "code": "INVALID_FILE"}) from None
            return False
        except KeyError:
            return False
        return True

    header = file.read(12)
    if extension == ".ppt":
        # PowerPoint 97-2003 使用 OLE 复合文档容器，不是 ZIP。
        return header.startswith(OLE_MAGIC)
    if extension == ".pdf":
        if not header.startswith(b"%PDF-"):
            return False
        file.seek(max(0, file.seek(0, 2) - 1024))
        if not file.read().rstrip().endswith(b"%%EOF"):
            raise HTTPException(400, detail={"detail": "PDF 文件损坏", "code": "INVALID_FILE"})
        return True
    if extension == ".wav":
        return header.startswith(b"RIFF") and header[8:12] == b"WAVE"
    if extension == ".m4a":
        return len(header) == 12 and header[4:8] == b"ftyp"
    return header.startswith(b"ID3") or (len(header) >= 4 and header[0] == 0xFF and header[1] & 0xE0 == 0xE0)


def material_path(material: Material) -> Path:
    path = Path(material.storage_path)
    if not path.is_absolute():
        path = DATABASE_PATH.parent.parent / path
    return path


def material_file_url(material: Material) -> str | None:
    path = material_path(material)
    if not path.is_file():
        return None
    if path.suffix.lower() != Path(material.filename).suffix.lower():
        return None
    return f"/files/{material.id}"


def save_material(
    db: Session,
    session_id: str,
    material_type: MaterialType,
    upload: UploadFile,
    caption: str | None = None,
) -> MaterialResponse:
    file = upload.file
    size = file.seek(0, 2)
    if size == 0:
        raise HTTPException(400, detail={"detail": "文件为空", "code": "INVALID_FILE"})
    if size > MAX_FILE_SIZE:
        raise HTTPException(413, detail={"detail": "文件大小超过 50 MiB", "code": "FILE_TOO_LARGE"})

    filename = Path((upload.filename or "").replace("\\", "/")).name.strip()
    if any(ord(char) < 32 or ord(char) == 127 for char in filename):
        raise HTTPException(400, detail={"detail": "文件名包含无效字符", "code": "INVALID_FILE"})
    extension = Path(filename).suffix.lower()
    if extension not in EXTENSIONS[material_type]:
        raise HTTPException(415, detail={"detail": "文件扩展名与材料类型不匹配", "code": "UNSUPPORTED_FILE_TYPE"})
    file.seek(0)
    if not has_expected_format(file, extension):
        raise HTTPException(415, detail={"detail": "文件内容与声明格式不匹配", "code": "UNSUPPORTED_FILE_TYPE"})
    file.seek(0)

    material_id = f"material-{uuid4().hex}"
    destination = UPLOAD_DIR / f"{material_id}{extension}"
    is_note_image = material_type == MaterialType.note and is_image_extension(extension)
    status = MaterialStatus.completed if is_note_image else MaterialStatus.pending
    data = MaterialCreate(
        id=material_id,
        session_id=session_id,
        type=material_type,
        filename=filename,
        storage_path=str(destination),
        status=status,
    )
    material = Material.model_validate(data)

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    output = destination.open("xb")
    try:
        with output:
            copyfileobj(file, output, length=CHUNK_SIZE)
        db.add(material)
        db.flush()
        if is_note_image:
            db.add(OCRResult(id=f"ocr-{uuid4().hex}", material_id=material_id))
        if is_note_image and caption and caption.strip():
            db.add(Note.model_validate(NoteCreate(
                id=f"note-{uuid4().hex}",
                material_id=material_id,
                text=caption.strip(),
            )))
        elif material_type == MaterialType.note and extension in {".txt", ".md"}:
            text = destination.read_text(encoding="utf-8-sig").strip()
            if text:
                material.status = MaterialStatus.completed
                db.add(Note.model_validate(NoteCreate(
                    id=f"note-{uuid4().hex}",
                    material_id=material_id,
                    text=text,
                )))
                db.flush()
                from .note_gaps import refresh_note_gap_clues
                refresh_note_gap_clues(db, session_id)
        elif material_type == MaterialType.slide and extension == ".pdf":
            from .slides import parse_pdf_material
            try:
                parse_pdf_material(db, material)
            except Exception:
                logger.exception("PDF 课件解析失败 material_id=%s", material_id)
        db.commit()
    except Exception:
        try:
            db.rollback()
        finally:
            destination.unlink(missing_ok=True)
        raise

    return MaterialResponse.model_validate(material)


def delete_material(db: Session, session_id: str, material_id: str) -> None:
    """删除材料及其识别内容、证据和不再有证据的线索。"""
    material = db.get(Material, material_id)
    if material is None or material.session_id != session_id:
        raise HTTPException(404, detail={"detail": "材料不存在", "code": "MATERIAL_NOT_FOUND"})

    ocr_tasks = db.exec(select(OCRResult).where(OCRResult.material_id == material_id)).all()
    if any(task.status in (TaskStatus.pending, TaskStatus.processing) for task in ocr_tasks):
        raise HTTPException(409, detail={
            "detail": "材料仍在识别中，请等待任务结束后再删除。",
            "code": "MATERIAL_BUSY",
        })

    notes = db.exec(select(Note).where(Note.material_id == material_id)).all()
    slides = db.exec(select(Slide).where(Slide.material_id == material_id)).all()
    segments = db.exec(
        select(TranscriptSegment).where(TranscriptSegment.material_id == material_id)
    ).all()
    note_ids = [note.id for note in notes]
    slide_ids = [slide.id for slide in slides]
    segment_ids = [segment.id for segment in segments]

    conditions = []
    if note_ids:
        conditions.append(ClueEvidence.note_id.in_(note_ids))
    if slide_ids:
        conditions.append(ClueEvidence.slide_id.in_(slide_ids))
    if segment_ids:
        conditions.append(ClueEvidence.transcript_segment_id.in_(segment_ids))

    clue_ids: set[str] = set()
    if conditions:
        evidence_rows = db.exec(select(ClueEvidence).where(or_(*conditions))).all()
        clue_ids = {row.clue_id for row in evidence_rows}
        for row in evidence_rows:
            db.delete(row)
    if clue_ids:
        db.flush()
        remaining = set(db.exec(
            select(ClueEvidence.clue_id).where(ClueEvidence.clue_id.in_(clue_ids))
        ).all())
        empty_ids = clue_ids - remaining
        if empty_ids:
            actions = db.exec(
                select(ReviewAction).where(ReviewAction.clue_id.in_(empty_ids))
            ).all()
            for action in actions:
                db.delete(action)
            clues = db.exec(select(ReviewClue).where(ReviewClue.id.in_(empty_ids))).all()
            for clue in clues:
                db.delete(clue)
    if segment_ids:
        sources = db.exec(
            select(VideoSegmentSource).where(VideoSegmentSource.id.in_(segment_ids))
        ).all()
        for source in sources:
            db.delete(source)
    db.flush()

    for task in ocr_tasks:
        db.delete(task)
    if material.id.startswith("video-transcript-"):
        video_task = db.get(MediaProcessingTask, material.id.removeprefix("video-transcript-"))
        if video_task is not None:
            db.delete(video_task)
    db.flush()
    for note in notes:
        db.delete(note)
    for slide in slides:
        db.delete(slide)
    for segment in segments:
        db.delete(segment)
    db.flush()
    path = material_path(material)
    db.delete(material)
    db.flush()

    from .note_gaps import refresh_note_gap_clues
    refresh_note_gap_clues(db, session_id)
    db.commit()

    try:
        resolved = path.resolve()
        if resolved.is_relative_to(UPLOAD_DIR.resolve()):
            resolved.unlink(missing_ok=True)
    except OSError:
        logger.warning("删除材料文件失败 material_id=%s", material_id, exc_info=True)


def delete_media_link(db: Session, link_id: str) -> None:
    """删除视频外链及对应转写任务、自动生成的转写材料与证据。"""
    link = db.get(MediaLink, link_id)
    if link is None:
        raise HTTPException(404, detail={"detail": "视频链接不存在", "code": "MEDIA_LINK_NOT_FOUND"})
    task = db.exec(
        select(MediaProcessingTask).where(MediaProcessingTask.link_id == link_id)
    ).first()
    if task is not None and task.status in (TaskStatus.pending, TaskStatus.processing):
        raise HTTPException(409, detail={
            "detail": "视频正在转写，请先取消转写再删除。",
            "code": "MEDIA_LINK_BUSY",
        })
    if task is not None:
        transcript = db.get(Material, f"video-transcript-{task.id}")
        if transcript is not None:
            delete_material(db, transcript.session_id, transcript.id)

    link = db.get(MediaLink, link_id)
    if link is None:
        return
    task = db.exec(
        select(MediaProcessingTask).where(MediaProcessingTask.link_id == link_id)
    ).first()
    if task is not None:
        db.delete(task)
        db.flush()
    db.delete(link)
    db.commit()
