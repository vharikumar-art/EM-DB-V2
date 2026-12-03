from fastapi import APIRouter, Depends, HTTPException, status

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
            "app/chatbot/documents/user_guide.pdf",
            "guidance"
        ),
        (
            "app/chatbot/documents/troubleshooting_guide.pdf",
            "troubleshooting"
        )
    ])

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
