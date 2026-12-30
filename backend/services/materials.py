import codecs
import logging
import re
from pathlib import Path
from shutil import copyfileobj
from typing import BinaryIO
from uuid import uuid4
from zipfile import BadZipFile, ZipFile

from fastapi import HTTPException, UploadFile
from sqlmodel import Session

from ..database import DATABASE_PATH
from ..models import Material, Note, OCRResult
from ..models.schemas import MaterialCreate, MaterialResponse, MaterialStatus, MaterialType, NoteCreate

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
