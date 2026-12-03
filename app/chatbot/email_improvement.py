
from app.chatbot.chain import get_chat_model
from pydantic import BaseModel, Field


class EmailImprovementResult(BaseModel):
    subject: str = Field(description="The updated email subject.")
    email_content: str = Field(description="The updated email body only.")
    explanation: str = Field(description="A short explanation of the changes.")


def _build_email_prompt(
    user_message: str,
    current_email: str,
    current_subject: str | None = None,
    conversation_history: list[dict] | None = None,
    original_email: str | None = None,
) -> str:

    if not user_message or not user_message.strip():
        raise ValueError("User message cannot be empty.")

    if not current_email or not current_email.strip():
        raise ValueError("Current email content cannot be empty.")

    conversation_history = conversation_history or []

    history_text = "\n".join(
        f"{message['role']}: {message['content']}"
        for message in conversation_history[-40:]
    )

    prompt = f"""
You are an expert email content improvement assistant.

Understand the user's latest instruction using the conversation history.

Conversation history:
{history_text or "No previous conversation."}

Original email:
{original_email or "Not available."}

Current email subject:
{current_subject or "Not provided."}

Current email content:
{current_email}

Latest user instruction:
{user_message}

Instructions:
- Infer the requested operation from the user's natural language.
- Support rewriting, shortening, professionalizing, friendly rewriting,
  generating alternatives, and subject-line changes.
- If no subject was provided, create a concise, relevant subject based only
  on the email content. Do not ask the user to provide one.
- If the user's message is the email content itself and has no separate
  editing instruction, lightly polish it while preserving its meaning.
- Apply follow-up instructions to the current email, not the original,
  unless the user explicitly asks to restore the original.
- Preserve the original meaning and factual information.
- Do not invent offers, discounts, statistics, or guarantees.
- Avoid misleading urgency and exaggerated promotional language.
- Avoid excessive capitalization and repeated punctuation.
- Do not guarantee inbox delivery or spam-filter avoidance.
- If the user asks a question about the email, answer that question
  instead of automatically rewriting it.
- Clearly identify the updated subject and email content when applicable.

Return a clear and useful response.
"""
    return prompt


def _result_dict(
    response: EmailImprovementResult,
    current_subject: str | None,
    current_email: str,
    user_message: str,
    original_email: str | None,
) -> dict:
    return {
        "original_subject": current_subject,
        "original_content": original_email or current_email,
        "current_subject": response.subject,
        "current_content": response.email_content,
        "user_message": user_message,
        "subject": response.subject,
        "email_content": response.email_content,
        "explanation": response.explanation,
    }


def improve_email_content(
    user_message: str,
    current_email: str,
    current_subject: str | None = None,
    conversation_history: list[dict] | None = None,
    original_email: str | None = None,
) -> dict:
    prompt = _build_email_prompt(
        user_message,
        current_email,
        current_subject,
        conversation_history,
        original_email,
    )
    response = get_chat_model().with_structured_output(
        EmailImprovementResult
    ).invoke(prompt)

    return _result_dict(
        response,
        current_subject,
        current_email,
        user_message,
        original_email,
    )


async def improve_email_content_async(
    user_message: str,
    current_email: str,
    current_subject: str | None = None,
    conversation_history: list[dict] | None = None,
    original_email: str | None = None,
) -> dict:
    prompt = _build_email_prompt(
        user_message,
        current_email,
        current_subject,
        conversation_history,
        original_email,
    )
    response = await get_chat_model().with_structured_output(
        EmailImprovementResult
    ).ainvoke(prompt)

    return _result_dict(
        response,
        current_subject,
        current_email,
        user_message,
        original_email,
    )
