import asyncio
from collections import Counter
from types import SimpleNamespace

import pytest

from app.chatbot import chain


class FakeRedis:
    def __init__(self):
        self.active = {}
        self.last_selected = 0

    async def eval(self, script, number_of_keys, *keys):
        if "INCR" in script:
            active_key_count = number_of_keys - 1
            selected_index = min(
                (
                    (self.last_selected + offset) % active_key_count
                    for offset in range(active_key_count)
                ),
                key=lambda index: self.active.get(keys[index], 0),
            )
            selected_key = keys[selected_index]
            self.active[selected_key] = self.active.get(selected_key, 0) + 1
            self.last_selected = selected_index + 1
            return selected_index + 1

        key = keys[0]
        active = self.active.get(key, 0)
        if active <= 1:
            self.active.pop(key, None)
        else:
            self.active[key] = active - 1
        return 1


@pytest.mark.asyncio
async def test_chat_model_calls_use_least_busy_keys_and_release_slots(monkeypatch):
    api_keys = ("key-one", "key-two", "key-three", "key-four")
    selected_keys = []
    all_started = asyncio.Event()
    release_calls = asyncio.Event()

    class FakeChatModel:
        def __init__(self, api_key):
            self.api_key = api_key

        async def ainvoke(self, prompt):
            selected_keys.append(self.api_key)
            if len(selected_keys) == 9:
                all_started.set()
            await release_calls.wait()
            return self.api_key

    monkeypatch.setattr(
        chain,
        "settings",
        SimpleNamespace(
            groq_api_keys=api_keys,
            chatbot_redis_prefix="test",
        ),
    )
    redis = FakeRedis()
    monkeypatch.setattr(chain.redis_client, "chatbot_redis_client", redis)
    monkeypatch.setattr(
        chain,
        "_get_chat_model_for_key",
        FakeChatModel,
    )

    tasks = [
        asyncio.create_task(chain.ainvoke_chat_model("test prompt"))
        for _ in range(9)
    ]
    await asyncio.wait_for(all_started.wait(), timeout=2)

    assert Counter(selected_keys) == {
        "key-one": 3,
        "key-two": 2,
        "key-three": 2,
        "key-four": 2,
    }

    release_calls.set()
    results = await asyncio.gather(*tasks)

    assert len(results) == 9
    assert redis.active == {}


@pytest.mark.asyncio
async def test_chat_model_releases_key_when_request_fails(monkeypatch):
    class FailingChatModel:
        async def ainvoke(self, prompt):
            raise RuntimeError("model request failed")

    monkeypatch.setattr(
        chain,
        "settings",
        SimpleNamespace(
            groq_api_keys=("key-one",),
            chatbot_redis_prefix="test",
        ),
    )
    redis = FakeRedis()
    monkeypatch.setattr(chain.redis_client, "chatbot_redis_client", redis)
    monkeypatch.setattr(
        chain,
        "_get_chat_model_for_key",
        lambda api_key: FailingChatModel(),
    )

    with pytest.raises(RuntimeError, match="model request failed"):
        await chain.ainvoke_chat_model("test prompt")

    assert redis.active == {}
