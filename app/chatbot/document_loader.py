from pathlib import Path

from pypdf import PdfReader
from langchain_core.documents import Document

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