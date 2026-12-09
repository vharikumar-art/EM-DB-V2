from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET

from pypdf import PdfReader
from langchain_core.documents import Document


def load_docx(file_path: str | Path) -> list[Document]:
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"DOCX file not found: {file_path}")

    if file_path.suffix.lower() != ".docx":
        raise ValueError("Only DOCX files are supported. Provided file is not a DOCX.")

    with zipfile.ZipFile(file_path) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))

    namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paragraphs: list[str] = []

    for paragraph in root.findall(".//w:p", namespace):
        text = "".join(
            node.text or ""
            for node in paragraph.findall(".//w:t", namespace)
        ).strip()
        if text:
            paragraphs.append(text)

    text = "\n".join(paragraphs).strip()
    if not text:
        raise ValueError("No text could be extracted from the DOCX.")

    return [
        Document(
            page_content=text,
            metadata={
                "source": file_path.name,
                "page_number": 1,
            },
        )
    ]


def load_document(file_path: str | Path) -> list[Document]:
    suffix = Path(file_path).suffix.lower()
    if suffix == ".pdf":
        return load_pdf(file_path)
    if suffix == ".docx":
        return load_docx(file_path)
    raise ValueError("Only PDF and DOCX files are supported.")

def load_pdf(file_path:str | Path) -> list[Document]:
    """
    Extract text from a PDF and return one LangChain Document
    per page, preserving page number and source metadata.

    """

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"PDF file not found: {file_path}")

    if file_path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported. Provided file is not a PDF.")

    reader = PdfReader(file_path)
    documents : list[Document] = []

    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text()

        if not text or not text.strip():
            continue  # Skip empty pages
        document = Document(
            page_content=text.strip(),
            metadata={
                "source": str(file_path.name),
                "page_number": page_number,
            },
        )
        documents.append(document)
    if not documents:
        raise ValueError("No text could be extracted from the PDF.")
    return documents