from pathlib import Path
from uuid import uuid4

from sqlmodel import Session, select

from ..extractors.documents import extract_pdf_pages
from ..models import Material, Slide
from ..models.schemas import MaterialStatus, MaterialType, SlideCreate
from .materials import material_file_url, material_path


def parse_pdf_material(db: Session, material: Material, *, force: bool = False) -> int:
    """将 PDF 课件按页写入 Slide，并返回页数。"""
    if material.type != MaterialType.slide or Path(material.filename).suffix.lower() != ".pdf":
        return 0
    existing = db.exec(select(Slide).where(Slide.material_id == material.id)).all()
    if existing and not force:
        material.status = MaterialStatus.completed
        return len(existing)

    pages = extract_pdf_pages(material_path(material))
    file_url = material_file_url(material) or f"/files/{material.id}"
    existing_by_page = {slide.page: slide for slide in existing}
    for page_number, text in enumerate(pages, start=1):
        slide = existing_by_page.get(page_number)
        if slide is not None:
            slide.file_url = file_url
            slide.text = text or None
        else:
            db.add(Slide.model_validate(SlideCreate(
                id=f"slide-{uuid4().hex}",
                material_id=material.id,
                page=page_number,
                file_url=file_url,
                text=text or None,
            )))
    material.status = MaterialStatus.completed
    db.flush()
    return len(pages)
