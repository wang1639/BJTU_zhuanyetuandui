import codecs
import re
from pathlib import Path
from shutil import copyfileobj
from typing import BinaryIO
from uuid import uuid4
from zipfile import BadZipFile, ZipFile

from fastapi import HTTPException, UploadFile
from sqlmodel import Session

from ..database import DATABASE_PATH
from ..models import Material
from ..models.schemas import MaterialCreate, MaterialResponse, MaterialType

UPLOAD_DIR = DATABASE_PATH.parent / "uploads"
MAX_FILE_SIZE = 50 * 1024 * 1024
CHUNK_SIZE = 64 * 1024
EXTENSIONS = {
    MaterialType.audio: {".mp3", ".wav", ".m4a"},
    MaterialType.transcript: {".txt", ".srt", ".vtt"},
    MaterialType.slide: {".pdf", ".pptx"},
    MaterialType.note: {".txt", ".md"},
}
SRT_HEADER = re.compile(r"\s*[0-9]+\r?\n[0-9]{2,}:[0-9]{2}:[0-9]{2},[0-9]{3}[ \t]+-->")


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


def has_expected_format(file: BinaryIO, extension: str) -> bool:
    if extension in {".txt", ".md", ".srt", ".vtt"}:
        return validate_text(file, extension)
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


def save_material(db: Session, session_id: str, material_type: MaterialType, upload: UploadFile) -> MaterialResponse:
    file = upload.file
    size = file.seek(0, 2)
    if size == 0:
        raise HTTPException(400, detail={"detail": "文件为空", "code": "INVALID_FILE"})
    if size > MAX_FILE_SIZE:
        raise HTTPException(413, detail={"detail": "文件大小超过 50 MiB", "code": "FILE_TOO_LARGE"})

    filename = Path((upload.filename or "").replace("\\", "/")).name.strip()
    extension = Path(filename).suffix.lower()
    if extension not in EXTENSIONS[material_type]:
        raise HTTPException(415, detail={"detail": "文件扩展名与材料类型不匹配", "code": "UNSUPPORTED_FILE_TYPE"})
    file.seek(0)
    if not has_expected_format(file, extension):
        raise HTTPException(415, detail={"detail": "文件内容与声明格式不匹配", "code": "UNSUPPORTED_FILE_TYPE"})
    file.seek(0)

    material_id = f"material-{uuid4().hex}"
    destination = UPLOAD_DIR / f"{material_id}{extension}"
    data = MaterialCreate(
        id=material_id,
        session_id=session_id,
        type=material_type,
        filename=filename,
        storage_path=str(destination),
    )
    material = Material.model_validate(data)
    response = MaterialResponse.model_validate(material)

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    output = destination.open("xb")
    try:
        with output:
            copyfileobj(file, output, length=CHUNK_SIZE)
        db.add(material)
        db.commit()
    except Exception:
        try:
            db.rollback()
        finally:
            destination.unlink(missing_ok=True)
        raise

    return response
