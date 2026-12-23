from functools import lru_cache
from threading import Lock
from typing import Any

from langchain_groq import ChatGroq
from pydantic import BaseModel

from app.database import redis_client
from app.core.config import settings


_key_lock = Lock()
_active_requests: dict[str, int] = {}
_next_key_index = 0
_RESERVE_REDIS_SLOT_SCRIPT = """
local key_count = #KEYS - 1
local last_selected = tonumber(redis.call('GET', KEYS[#KEYS]) or '0')
local selected = 0
local least_active = nil
for offset = 1, key_count do
    local index = ((last_selected + offset - 1) % key_count) + 1
    local active = tonumber(redis.call('GET', KEYS[index]) or '0')
    if selected == 0 or active < least_active then
        selected = index
        least_active = active
    end
end
redis.call('INCR', KEYS[selected])
redis.call('EXPIRE', KEYS[selected], 300)
redis.call('SET', KEYS[#KEYS], selected)
return selected
"""
_RELEASE_REDIS_SLOT_SCRIPT = """
local active = tonumber(redis.call('GET', KEYS[1]) or '0')
if active <= 1 then
    redis.call('DEL', KEYS[1])
else
    redis.call('DECR', KEYS[1])
end
return 1
"""


@lru_cache(maxsize=4)
def _get_chat_model_for_key(api_key: str) -> ChatGroq:
    return ChatGroq(
        model=settings.GROQ_MODEL,
        api_key=api_key,
        temperature=0.2,
        max_tokens=1024,
    )


def _reserve_chat_model() -> tuple[str, ChatGroq]:
    global _next_key_index

    api_keys = settings.groq_api_keys
    if not api_keys:
        raise ValueError("At least one Groq API key must be configured.")

    with _key_lock:
        selected_index = min(
            range(len(api_keys)),
            key=lambda index: (
                _active_requests.get(api_keys[index], 0),
                (index - _next_key_index) % len(api_keys),
            ),
        )
        api_key = api_keys[selected_index]
        _active_requests[api_key] = _active_requests.get(api_key, 0) + 1
        _next_key_index = (selected_index + 1) % len(api_keys)

    try:
        return api_key, _get_chat_model_for_key(api_key)
    except Exception:
        _release_chat_model(api_key)
        raise


def _release_chat_model(api_key: str) -> None:
    with _key_lock:
        active_count = _active_requests.get(api_key, 0)
        if active_count <= 1:
            _active_requests.pop(api_key, None)
        else:
            _active_requests[api_key] = active_count - 1


async def _reserve_async_chat_model() -> tuple[str, str, ChatGroq]:
    api_keys = settings.groq_api_keys
    if not api_keys:
        raise ValueError("At least one Groq API key must be configured.")

    client = redis_client.chatbot_redis_client
    if client is None:
        raise RuntimeError("Chatbot Redis is not connected.")

    redis_keys = [
        f"{settings.chatbot_redis_prefix}:groq:active:{index}"
        for index in range(len(api_keys))
    ]
    redis_keys.append(f"{settings.chatbot_redis_prefix}:groq:last_key")
    selected_index = int(
        await client.eval(
            _RESERVE_REDIS_SLOT_SCRIPT,
            len(redis_keys),
            *redis_keys,
        )
    ) - 1
    redis_key = redis_keys[selected_index]
    api_key = api_keys[selected_index]

    try:
        model = _get_chat_model_for_key(api_key)
    except Exception:
        await client.eval(_RELEASE_REDIS_SLOT_SCRIPT, 1, redis_key)
        raise

    return redis_key, api_key, model


async def _release_async_chat_model(redis_key: str) -> None:
    client = redis_client.chatbot_redis_client
    if client is None:
        raise RuntimeError("Chatbot Redis disconnected before Groq request completed.")
    await client.eval(_RELEASE_REDIS_SLOT_SCRIPT, 1, redis_key)


def invoke_chat_model(
    prompt: Any,
    output_schema: type[BaseModel] | None = None,
) -> Any:
    api_key, model = _reserve_chat_model()
    try:
        runnable = (
            model.with_structured_output(output_schema)
            if output_schema is not None
            else model
        )
        return runnable.invoke(prompt)
    finally:
        _release_chat_model(api_key)


async def ainvoke_chat_model(
    prompt: Any,
    output_schema: type[BaseModel] | None = None,
) -> Any:
    redis_key, _, model = await _reserve_async_chat_model()
    try:
        runnable = (
            model.with_structured_output(output_schema)
            if output_schema is not None
            else model
        )
        return await runnable.ainvoke(prompt)
    finally:
        await _release_async_chat_model(redis_key)
