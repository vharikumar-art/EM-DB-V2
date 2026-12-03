from unittest.mock import AsyncMock

import pytest

from app.chatbot import conversation_manager, service


@pytest.mark.asyncio
async def test_initialize_email_state_accepts_missing_subject(monkeypatch):
    redis_mock = AsyncMock()
    redis_mock.hgetall.side_effect = [
        {"user_id": "user-1"},
        {},
    ]
    monkeypatch.setattr(
        conversation_manager.redis_client,
        "chatbot_redis_client",
        redis_mock,
    )

    state = await conversation_manager.initialize_email_state(
        "conversation-1",
        "user-1",
        None,
        "Email body",
    )

    assert state["original_subject"] == ""
    assert state["current_subject"] == ""
    redis_mock.hset.assert_awaited_once_with(
        f"{conversation_manager.settings.chatbot_redis_prefix}:"
        "email_state:conversation-1",
        mapping={
            "original_subject": "",
            "original_content": "Email body",
            "current_subject": "",
            "current_content": "Email body",
        },
    )


@pytest.mark.asyncio
async def test_chat_generates_email_subject_when_missing(monkeypatch):
    monkeypatch.setattr(
        service.conversation_manager,
        "get_conversation",
        AsyncMock(return_value={"user_id": "user-1"}),
    )
    monkeypatch.setattr(
        service.conversation_manager,
        "get_messages",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        service,
        "classify_question_async",
        AsyncMock(
            return_value={
                "category": "email_improvement",
                "search_query": "Improve email professionally",
            }
        ),
    )
    monkeypatch.setattr(
        service.conversation_manager,
        "get_email_state",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        service.conversation_manager,
        "initialize_email_state",
        AsyncMock(
            return_value={
                "original_subject": "",
                "original_content": "Email body",
                "current_subject": "",
                "current_content": "Email body",
            }
        ),
    )
    monkeypatch.setattr(
        service,
        "improve_email_content_async",
        AsyncMock(
            return_value={
                "subject": "A generated subject",
                "email_content": "Improved email body",
                "explanation": "Improved clarity.",
            }
        ),
    )
    monkeypatch.setattr(
        service.conversation_manager,
        "update_email_state",
        AsyncMock(return_value={}),
    )
    monkeypatch.setattr(
        service.conversation_manager,
        "save_message",
        AsyncMock(),
    )

    result = await service.process_chat_message(
        user_id="user-1",
        message="Make this email more professional.",
        conversation_id="conversation-1",
        content="Email body",
    )

    assert result["subject"] == "A generated subject"
    assert result["email_content"] == "Improved email body"
    assert "Email updated" in result["response"]
    assert "A generated subject" not in result["response"]
    assert "Improved email body" not in result["response"]


@pytest.mark.asyncio
async def test_chat_uses_pasted_email_as_content_when_content_field_is_missing(
    monkeypatch,
):
    email_body = (
        "Dear Professor, I am reaching out to learn more about your current "
        "academic and research activities. Are you working on any manuscripts "
        "that you are planning to publish? I would be glad to learn about "
        "your requirements. Best regards, Dr. Sumit Kumar"
    )
    initialize_state = AsyncMock(
        return_value={
            "original_subject": "",
            "original_content": email_body,
            "current_subject": "",
            "current_content": email_body,
        }
    )
    improve_email = AsyncMock(
        return_value={
            "subject": "Research collaboration",
            "email_content": "Improved email body",
            "explanation": "Improved clarity.",
        }
    )

    monkeypatch.setattr(
        service.conversation_manager,
        "get_conversation",
        AsyncMock(return_value={"user_id": "user-1"}),
    )
    monkeypatch.setattr(
        service.conversation_manager,
        "get_messages",
        AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        service,
        "classify_question_async",
        AsyncMock(
            return_value={
                "category": "email_improvement",
                "search_query": email_body,
            }
        ),
    )
    monkeypatch.setattr(
        service.conversation_manager,
        "get_email_state",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        service.conversation_manager,
        "initialize_email_state",
        initialize_state,
    )
    monkeypatch.setattr(service, "improve_email_content_async", improve_email)
    monkeypatch.setattr(
        service.conversation_manager,
        "update_email_state",
        AsyncMock(return_value={}),
    )
    monkeypatch.setattr(
        service.conversation_manager,
        "save_message",
        AsyncMock(),
    )

    result = await service.process_chat_message(
        user_id="user-1",
        message=email_body,
        conversation_id="conversation-1",
    )

    initialize_state.assert_awaited_once_with(
        "conversation-1",
        "user-1",
        None,
        email_body,
    )
    improve_email.assert_awaited_once()
    assert result["subject"] == "Research collaboration"
    assert "Improved email body" not in result["response"]


def test_compacts_email_body_blank_lines():
    assert service._compact_email_content(
        "Dear Professor,\r\n\r\nI hope you are well.\n\nRegards,\nAlex"
    ) == "Dear Professor,\nI hope you are well.\nRegards,\nAlex"
