from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    conversation_id: str | None = None
    message: str = Field(min_length=1)
    subject: str | None = None
    email_subject: str | None = None
    content: str | None = None
    email_content: str | None = None


class ChatResponse(BaseModel):
    conversation_id: str
    category: str
    response: str = Field(description="Sanitized HTML fragment for the assistant reply.")
    subject: str | None = None
    email_content: str | None = Field(
        default=None,
        description="Sanitized HTML fragment for the improved email body.",
    )