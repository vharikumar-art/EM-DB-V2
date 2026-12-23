# from uuid import uuid4
# from app.database import redis_client
# import json
# from app.core.config import settings


# MAX_CONVERSATION_MESSAGES = 40

# CONVERSATION_TTL = 86400  # 24 hours


# async def create_conversation(user_id: str) -> str:
#     if redis_client.chatbot_redis_client is None:
#         raise RuntimeError("Chatbot Redis connection is not initialized")

#     conversation_id = str(uuid4())
#     key = f"chatbot:local:conversation:{conversation_id}"

#     await redis_client.chatbot_redis_client.hset(
#         key,
#         mapping={
#             "user_id": user_id,
#             "conversation_id": conversation_id,
#         },
#     )

#     await redis_client.chatbot_redis_client.expire(
#         key,
#         CONVERSATION_TTL,
#     )

#     return conversation_id


# async def get_conversation(conversation_id: str, user_id: str) -> dict | None:

#     key = f"chatbot:local:conversation:{conversation_id}"
#     conversation_data = await redis_client.chatbot_redis_client.hgetall(key)

#     if not conversation_data:
#         return None

#     if conversation_data.get("user_id") != user_id:
#         raise ValueError("User ID does not match the conversation")

#     return conversation_data






# async def save_message(
#     conversation_id: str,
#     user_id: str,
#     role: str,
#     content: str,
# ) -> None:
#     if role not in {"user", "assistant"}:
#         raise ValueError("Role must be 'user' or 'assistant'")

#     if not content.strip():
#         raise ValueError("Message content cannot be empty")

#     conversation = await get_conversation(conversation_id, user_id)

#     if conversation is None:
#         raise ValueError("Conversation not found")

#     key = f"chatbot:local:messages:{conversation_id}"

#     message = {
#         "role": role,
#         "content": content,
#     }

#     async with redis_client.chatbot_redis_client.pipeline(
#         transaction=True
#     ) as pipe:
#         pipe.rpush(key, json.dumps(message))
#         pipe.ltrim(key, -MAX_CONVERSATION_MESSAGES, -1)
#         pipe.expire(key, CONVERSATION_TTL)
#         pipe.expire(
#             f"chatbot:local:conversation:{conversation_id}",
#             CONVERSATION_TTL,
#         )
#         await pipe.execute()


# async def get_messages(
#         conversation_id:str,
#         user_id: str,
# ) -> list[dict]:

#     conversation = await get_conversation(conversation_id, user_id)

#     if conversation is None:
#         raise ValueError("Conversation not found")

#     key = f"chatbot:local:messages:{conversation_id}"

#     messages = await redis_client.chatbot_redis_client.lrange(
#         key, 0, -1
#     )

#     return [json.loads(message) for message in messages]



import json
from uuid import uuid4

from app.core.config import settings
from app.database import redis_client


MAX_CONVERSATION_MESSAGES = 40

CONVERSATION_TTL = 86400  # 24 hours


async def create_conversation(user_id: str) -> str:
    if redis_client.chatbot_redis_client is None:
        raise RuntimeError("Chatbot Redis connection is not initialized")

    conversation_id = str(uuid4())
    key = (
        f"{settings.chatbot_redis_prefix}:"
        f"conversation:{conversation_id}"
    )

    await redis_client.chatbot_redis_client.hset(
        key,
        mapping={
            "user_id": user_id,
            "conversation_id": conversation_id,
        },
    )

    await redis_client.chatbot_redis_client.expire(
        key,
        CONVERSATION_TTL,
    )

    return conversation_id


async def get_conversation(
    conversation_id: str,
    user_id: str,
) -> dict | None:

    key = (
        f"{settings.chatbot_redis_prefix}:"
        f"conversation:{conversation_id}"
    )

    conversation_data = await redis_client.chatbot_redis_client.hgetall(
        key
    )

    if not conversation_data:
        return None

    if conversation_data.get("user_id") != user_id:
        raise ValueError("User ID does not match the conversation")

    return conversation_data


async def save_message(
    conversation_id: str,
    user_id: str,
    role: str,
    content: str,
    category: str | None = None,
    search_query: str | None = None,
) -> None:

    if role not in {"user", "assistant"}:
        raise ValueError("Role must be 'user' or 'assistant'")

    if not content.strip():
        raise ValueError("Message content cannot be empty")

    conversation = await get_conversation(
        conversation_id,
        user_id,
    )

    if conversation is None:
        raise ValueError("Conversation not found")

    key = (
        f"{settings.chatbot_redis_prefix}:"
        f"messages:{conversation_id}"
    )

    message = {
        "role": role,
        "content": content,
    }
    if category is not None:
        message["category"] = category
    if search_query is not None:
        message["search_query"] = search_query

    async with redis_client.chatbot_redis_client.pipeline(
        transaction=True
    ) as pipe:

        pipe.rpush(key, json.dumps(message))

        pipe.ltrim(
            key,
            -MAX_CONVERSATION_MESSAGES,
            -1,
        )

        pipe.expire(key, CONVERSATION_TTL)

        pipe.expire(
            f"{settings.chatbot_redis_prefix}:"
            f"conversation:{conversation_id}",
            CONVERSATION_TTL,
        )

        await pipe.execute()


async def get_messages(
    conversation_id: str,
    user_id: str,
) -> list[dict]:

    conversation = await get_conversation(
        conversation_id,
        user_id,
    )

    if conversation is None:
        raise ValueError("Conversation not found")

    key = (
        f"{settings.chatbot_redis_prefix}:"
        f"messages:{conversation_id}"
    )

    messages = await redis_client.chatbot_redis_client.lrange(
        key,
        0,
        -1,
    )

    return [
        json.loads(message)
        for message in messages
    ]


async def get_email_state(
    conversation_id: str,
    user_id: str,
) -> dict | None:
    conversation = await get_conversation(
        conversation_id,
        user_id,
    )

    if conversation is None:
        raise ValueError("Conversation not found.")

    key = (
        f"{settings.chatbot_redis_prefix}:"
        f"email_state:{conversation_id}"
    )
    state = await redis_client.chatbot_redis_client.hgetall(key)
    return state or None



async def initialize_email_state(
    conversation_id: str,
    user_id: str,
    subject: str | None,
    content: str,
) -> dict:

    if not content or not content.strip():
        raise ValueError("Email content cannot be empty.")

    conversation = await get_conversation(
        conversation_id,
        user_id,
    )

    if conversation is None:
        raise ValueError("Conversation not found.")

    key = (
        f"{settings.chatbot_redis_prefix}:"
        f"email_state:{conversation_id}"
    )

    existing_state = await redis_client.chatbot_redis_client.hgetall(key)
    if existing_state:
        return existing_state

    email_state = {
        "original_subject": (subject or "").strip(),
        "original_content": content,
        "current_subject": (subject or "").strip(),
        "current_content": content,
    }

    await redis_client.chatbot_redis_client.hset(
        key,
        mapping=email_state,
    )

    await redis_client.chatbot_redis_client.expire(
        key,
        CONVERSATION_TTL,
    )

    return email_state


async def update_email_state(
    conversation_id: str,
    user_id: str,
    subject: str,
    content: str,
) -> dict:

    if not subject or not subject.strip():
        raise ValueError("Updated email subject cannot be empty.")

    if not content or not content.strip():
        raise ValueError("Updated email content cannot be empty.")

    conversation = await get_conversation(
        conversation_id,
        user_id,
    )

    if conversation is None:
        raise ValueError("Conversation not found.")

    key = (
        f"{settings.chatbot_redis_prefix}:"
        f"email_state:{conversation_id}"
    )

    existing_state = (
        await redis_client.chatbot_redis_client.hgetall(key)
    )

    if not existing_state:
        raise ValueError("Email state has not been initialized.")

    await redis_client.chatbot_redis_client.hset(
        key,
        mapping={
            "current_subject": subject,
            "current_content": content,
        },
    )

    await redis_client.chatbot_redis_client.expire(
        key,
        CONVERSATION_TTL,
    )

    existing_state.update({
        "current_subject": subject,
        "current_content": content,
    })

    return existing_state
