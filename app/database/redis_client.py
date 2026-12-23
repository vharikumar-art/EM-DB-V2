
import redis.asyncio as redis

redis_client = None
chatbot_redis_client = None


async def connect_redis():
    global redis_client, chatbot_redis_client

    # Existing dropdown cache - DB 0
    redis_client = redis.Redis(
        host="127.0.0.1",
        port=6379,
        db=0,
        decode_responses=True,
    )

    # Chatbot conversations - DB 3
    chatbot_redis_client = redis.Redis(
        host="127.0.0.1",
        port=6379,
        db=3,
        decode_responses=True,
    )

    await redis_client.ping()
    await chatbot_redis_client.ping()

    print("Redis DB 0 connected successfully")
    print("Chatbot Redis DB 3 connected successfully")


async def close_redis():
    global redis_client, chatbot_redis_client

    if redis_client:
        await redis_client.aclose()
        redis_client = None

    if chatbot_redis_client:
        await chatbot_redis_client.aclose()
        chatbot_redis_client = None

    print("Redis connections closed")
