
import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.chatbot import conversation_manager


@pytest.fixture
def mock_redis(monkeypatch):
    redis_mock = MagicMock()

    redis_mock.hset = AsyncMock()
    redis_mock.expire = AsyncMock()
    redis_mock.hgetall = AsyncMock()
    redis_mock.lrange = AsyncMock()

    pipeline_mock = MagicMock()
    pipeline_mock.rpush = MagicMock()
    pipeline_mock.ltrim = MagicMock()
    pipeline_mock.expire = MagicMock()
    pipeline_mock.execute = AsyncMock()

    pipeline_context = MagicMock()
    pipeline_context.__aenter__ = AsyncMock(
        return_value=pipeline_mock
    )
    pipeline_context.__aexit__ = AsyncMock(
        return_value=None
    )

    redis_mock.pipeline.return_value = pipeline_context

    monkeypatch.setattr(
        conversation_manager.redis_client,
        "chatbot_redis_client",
        redis_mock,
    )

    return redis_mock, pipeline_mock


@pytest.mark.asyncio
async def test_create_conversation(mock_redis):
    redis_mock, _ = mock_redis

    conversation_id = await conversation_manager.create_conversation(
        user_id="test_user_123"
    )

    assert conversation_id is not None

    expected_key = (
        f"{conversation_manager.settings.chatbot_redis_prefix}:"
        f"conversation:{conversation_id}"
    )

    redis_mock.hset.assert_awaited_once_with(
        expected_key,
        mapping={
            "user_id": "test_user_123",
            "conversation_id": conversation_id,
        },
    )

    redis_mock.expire.assert_awaited_once_with(
        expected_key,
        conversation_manager.CONVERSATION_TTL,
    )


@pytest.mark.asyncio
async def test_get_conversation_ownership(mock_redis):
    redis_mock, _ = mock_redis

    redis_mock.hgetall.return_value = {
        "user_id": "test_user_123",
        "conversation_id": "test_conversation_123",
    }

    # Authorized user
    conversation = await conversation_manager.get_conversation(
        conversation_id="test_conversation_123",
        user_id="test_user_123",
    )

    assert conversation["user_id"] == "test_user_123"

    # Unauthorized user
    with pytest.raises(ValueError, match="User ID does not match"):
        await conversation_manager.get_conversation(
            conversation_id="test_conversation_123",
            user_id="another_user",
        )
@pytest.mark.asyncio
async def test_save_message(mock_redis):
    redis_mock, pipeline_mock = mock_redis

    redis_mock.hgetall.return_value = {
        "user_id": "test_user_123",
        "conversation_id": "test_conversation_123",
    }

    await conversation_manager.save_message(
        conversation_id="test_conversation_123",
        user_id="test_user_123",
        role="user",
        content="How do I create a campaign?",
    )

    expected_key = (
        f"{conversation_manager.settings.chatbot_redis_prefix}:"
        "messages:test_conversation_123"
    )

    expected_message = {
        "role": "user",
        "content": "How do I create a campaign?",
    }

    pipeline_mock.rpush.assert_called_once_with(
        expected_key,
        json.dumps(expected_message),
    )

    pipeline_mock.ltrim.assert_called_once_with(
        expected_key,
        -40,
        -1,
    )

    pipeline_mock.expire.assert_any_call(
        expected_key,
        86400,
    )

    pipeline_mock.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_save_message_preserves_category_for_followups(mock_redis):
    redis_mock, pipeline_mock = mock_redis
    redis_mock.hgetall.return_value = {
        "user_id": "test_user_123",
        "conversation_id": "test_conversation_123",
    }

    await conversation_manager.save_message(
        conversation_id="test_conversation_123",
        user_id="test_user_123",
        role="user",
        content="How do I upload a contact file?",
        category="guidance",
        search_query="How to upload a contact file",
    )

    expected_key = (
        f"{conversation_manager.settings.chatbot_redis_prefix}:"
        "messages:test_conversation_123"
    )
    saved_message = json.loads(pipeline_mock.rpush.call_args.args[1])

    assert pipeline_mock.rpush.call_args.args[0] == expected_key
    assert saved_message == {
        "role": "user",
        "content": "How do I upload a contact file?",
        "category": "guidance",
        "search_query": "How to upload a contact file",
    }
