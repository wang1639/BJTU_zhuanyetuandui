from pathlib import Path

from pypdf import PdfReader


def extract_pdf_pages(path: Path) -> list[str]:
    """按页提取 PDF 文本，保留页序和页内换行。"""
    reader = PdfReader(str(path))
    if reader.is_encrypted:
        raise ValueError("PDF 已加密，无法读取页面文本")
    pages: list[str] = []
    for page in reader.pages:
        raw = page.extract_text() or ""
        lines = [" ".join(line.split()) for line in raw.splitlines()]
        pages.append("\n".join(line for line in lines if line).strip())
    if not pages:
        raise ValueError("PDF 中没有页面")
    return pages
