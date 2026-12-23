import asyncio
import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.core.dependencies import CurrentUser, get_current_user, require_super_admin
from app.chatbot.service import (
    ingest_knowledge_documents,
    process_chat_message,
)
from pydantic import BaseModel, Field
from app.chatbot.service import retrieve_knowledge_context
from app.chatbot.schema import ChatRequest, ChatResponse

router = APIRouter(
    prefix="/chatbot",
    tags=["Chatbot"]
)

class ChatbotSearchRequest(BaseModel):
    question: str = Field(min_length=1)
    limit: int = Field(default=5, ge=1, le=10)


@router.post(
    "/ingest",
    dependencies=[Depends(require_super_admin)]
)
async def ingest_documents_endpoint():
    return ingest_knowledge_documents([
        (
            "app/chatbot/documents/user_guide.docx",
            "guidance"
        ),
        (
            "app/chatbot/documents/troubleshooting_guide.pdf",
            "troubleshooting"
        )
    ])


@router.post(
    "/ingest/files",
    dependencies=[Depends(require_super_admin)]
)
async def ingest_uploaded_documents(
    files: list[UploadFile] = File(...),
    category: str = Form(...),
):
    if category not in {"guidance", "troubleshooting"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Category must be 'guidance' or 'troubleshooting'.",
        )

    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one file is required.",
        )

    documents_directory = Path("app/chatbot/documents")
    documents_directory.mkdir(parents=True, exist_ok=True)
    saved_documents: list[tuple[Path, str]] = []

    for uploaded_file in files:
        original_name = Path(uploaded_file.filename or "").name
        extension = Path(original_name).suffix.lower()

        if extension not in {".pdf", ".docx"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file type for '{original_name}'. Use PDF or DOCX.",
            )

        safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", original_name).strip("._")
        if not safe_name:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded file must have a valid filename.",
            )

        if not safe_name.lower().endswith(extension):
            safe_name = f"{safe_name}{extension}"

        contents = await uploaded_file.read()
        if not contents:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File '{original_name}' is empty.",
            )
        if len(contents) > 25 * 1024 * 1024:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File '{original_name}' exceeds the 25 MB limit.",
            )

        destination = documents_directory / safe_name
        await asyncio.to_thread(destination.write_bytes, contents)
        saved_documents.append((destination, category))

    try:
        result = await asyncio.to_thread(
            ingest_knowledge_documents,
            saved_documents,
        )
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return {
        **result,
        "filenames": [path.name for path, _ in saved_documents],
        "category": category,
    }

@router.post(
    "/search",
    dependencies=[Depends(require_super_admin)]
)
async def search_knowledge_endpoint(request: ChatbotSearchRequest):
    return retrieve_knowledge_context(
        question=request.question,
        limit=request.limit,
    )


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(
    request: ChatRequest,
    current_user: CurrentUser = Depends(get_current_user),
) -> ChatResponse:
    try:
        subject = request.subject or request.email_subject
        content = request.content or request.email_content

        result = await process_chat_message(
            user_id=current_user.user_id,
            message=request.message,
            conversation_id=request.conversation_id,
            subject=subject,
            content=content,
        )
        return ChatResponse(**result)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
