import pytest

from app.chatbot import service
from app.chatbot.service import _find_previous_email_body
from app.chatbot.email_improvement import _preserve_placeholder_casing
from app.chatbot.classifier import (
    _enforce_chatbot_scope,
    _is_language_rewrite_followup,
    get_quick_conversation_response,
)


def test_find_previous_email_body_uses_latest_matching_user_message():
    first_draft = (
        "Dear Professor, I am writing to share information about our "
        "research support services. Please let me know if you are interested."
    )
    latest_draft = (
        "Hello Dr. Smith, I wanted to follow up about the manuscript review. "
        "Please let me know whether you would like to discuss next steps."
    )
    history = [
        {"role": "user", "content": first_draft},
        {"role": "assistant", "content": "I updated the email."},
        {"role": "user", "content": latest_draft},
        {"role": "assistant", "content": "What would you like to change?"},
    ]

    assert _find_previous_email_body(history) == latest_draft


def test_find_previous_email_body_ignores_short_or_non_email_messages():
    history = [
        {"role": "user", "content": "Please update my profile settings."},
        {"role": "user", "content": "Hi, can you help me?"},
    ]

    assert _find_previous_email_body(history) is None


def test_email_improvement_preserves_placeholder_casing():
    assert _preserve_placeholder_casing(
        "Dear [name],",
        "<p>Dear [Name],</p>",
    ) == "<p>Dear [name],</p>"


def test_general_knowledge_classifications_are_out_of_scope():
    result = _enforce_chatbot_scope(
        {
            "category": "general",
            "supported": True,
            "search_query": "write a Python script",
        }
    )

    assert result["category"] == "unsupported"
    assert result["supported"] is False


def test_language_rewrite_only_applies_to_supported_application_answers():
    question = "Explain it in Tamil."

    assert _is_language_rewrite_followup(
        question,
        [
            {"role": "user", "category": "guidance", "content": "How do I create a campaign?"},
            {"role": "assistant", "content": "Follow these steps."},
        ],
    )
    assert not _is_language_rewrite_followup(
        question,
        [
            {"role": "user", "category": "unsupported", "content": "Write Python notes."},
            {"role": "assistant", "content": "I cannot help with that."},
        ],
    )


def test_common_greeting_typos_are_treated_as_greetings():
    for greeting in ("hollo", "hii", "helloo", "hallo"):
        assert get_quick_conversation_response(greeting) == (
            "Hello! How can I help you today?"
        )


def test_can_translate_the_fixed_scope_refusal_only():
    history = [
        {
            "role": "user",
            "category": "unsupported",
            "content": "Write Python notes.",
        },
        {
            "role": "assistant",
            "content": (
                "<div><p>I can help with MailEngine features and "
                "troubleshooting, email drafting, and brief greetings. "
                "I can't provide general programming lessons.</p></div>"
            ),
        },
    ]

    assert _is_language_rewrite_followup("sayy in Tamil", history)
    history.extend(
        [
            {"role": "user", "category": "unsupported", "content": "Another request."},
            {"role": "assistant", "content": "An unrelated answer."},
        ]
    )
    assert not _is_language_rewrite_followup("sayy in Tamil", history)


@pytest.mark.asyncio
async def test_submitting_email_without_an_instruction_asks_what_to_do(monkeypatch):
    draft = (
        "Dear Professor, I am writing to share information about our "
        "research support services. Please let me know if you are interested."
    )
    saved_content = {}

    async def classify_question_async(**kwargs):
        return {"category": "general", "search_query": ""}

    async def create_conversation(user_id):
        return "conversation-id"

    async def get_messages(conversation_id, user_id):
        return []

    async def get_email_state(conversation_id, user_id):
        return None

    async def initialize_email_state(conversation_id, user_id, subject, content):
        saved_content["content"] = content
        return {
            "original_subject": "",
            "original_content": content,
            "current_subject": "",
            "current_content": content,
        }

    async def save_message(*args, **kwargs):
        return None

    monkeypatch.setattr(service, "classify_question_async", classify_question_async)
    monkeypatch.setattr(service.conversation_manager, "create_conversation", create_conversation)
    monkeypatch.setattr(service.conversation_manager, "get_messages", get_messages)
    monkeypatch.setattr(service.conversation_manager, "get_email_state", get_email_state)
    monkeypatch.setattr(
        service.conversation_manager,
        "initialize_email_state",
        initialize_email_state,
    )
    monkeypatch.setattr(service.conversation_manager, "save_message", save_message)

    result = await service.process_chat_message(user_id="user-id", message=draft)

    assert saved_content["content"] == draft
    assert result["category"] == "email_improvement"
    assert "What would you like me to do with this email?" in result["response"]
    assert "<strong>Email draft received.</strong>" in result["response"]
    assert result["email_content"] is None


@pytest.mark.asyncio
async def test_email_update_confirmation_uses_separate_formatted_paragraphs(monkeypatch):
    async def classify_question_async(**kwargs):
        return {"category": "email_improvement", "search_query": ""}

    async def get_conversation(conversation_id, user_id):
        return {"id": conversation_id}

    async def get_messages(conversation_id, user_id):
        return []

    async def get_email_state(conversation_id, user_id):
        return {
            "original_subject": "Original",
            "original_content": "Original email body",
            "current_subject": "Original",
            "current_content": "Original email body",
        }

    async def improve_email_content_async(**kwargs):
        return {
            "subject": "Updated subject",
            "email_content": "<p>Updated <strong>email</strong>.</p>",
            "explanation": "The wording is clearer.",
        }

    async def update_email_state(*args, **kwargs):
        return {}

    async def save_message(*args, **kwargs):
        return None

    monkeypatch.setattr(service, "classify_question_async", classify_question_async)
    monkeypatch.setattr(service.conversation_manager, "get_conversation", get_conversation)
    monkeypatch.setattr(service.conversation_manager, "get_messages", get_messages)
    monkeypatch.setattr(service.conversation_manager, "get_email_state", get_email_state)
    monkeypatch.setattr(
        service,
        "improve_email_content_async",
        improve_email_content_async,
    )
    monkeypatch.setattr(
        service.conversation_manager,
        "update_email_state",
        update_email_state,
    )
    monkeypatch.setattr(service.conversation_manager, "save_message", save_message)

    result = await service.process_chat_message(
        user_id="user-id",
        conversation_id="conversation-id",
        message="Make this more professional.",
    )

    assert (
        "<p><strong>Email updated.</strong></p>"
        "<p>The wording is clearer.</p>"
    ) in result["response"]
    assert "<strong>email</strong>" in result["email_content"]
