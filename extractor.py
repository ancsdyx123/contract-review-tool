import zipfile
import xml.etree.ElementTree as ET


def extract_text(path: str, ext: str) -> str:
    if ext == "pdf":
        return _extract_pdf(path)
    return _extract_docx(path)


def _extract_pdf(path: str) -> str:
    import fitz
    doc = fitz.open(path)
    return "\n".join(page.get_text() for page in doc)


def _extract_docx(path: str) -> str:
    with zipfile.ZipFile(path) as z:
        raw = z.read("word/document.xml")
    root = ET.fromstring(raw)
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    lines = []
    for para in root.iter(f"{{{ns}}}p"):
        text = "".join(t.text or "" for t in para.iter(f"{{{ns}}}t"))
        if text.strip():
            lines.append(text)
    return "\n".join(lines)
