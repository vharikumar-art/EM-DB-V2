from collections import Counter

from app.chatbot.qdrant_store import get_qdrant_client
from app.core.config import settings


def test_qdrant_metadata():
    client = get_qdrant_client()

    points, next_page = client.scroll(
        collection_name=settings.QDRANT_COLLECTION_NAME,
        limit=200,
        with_payload=True,
        with_vectors=False,
    )

    print("\nTotal points:", len(points))
    print("Has more pages:", next_page is not None)

    categories = Counter()
    sources = Counter()

    for point in points:
        payload = point.payload or {}
        metadata = payload.get("metadata", {})

        category = metadata.get("category", "unknown")
        source = metadata.get("source", "unknown")

        categories[category] += 1
        sources[source] += 1

    print("\nCategory counts:", dict(categories))
    print("\nSource counts:", dict(sources))

    print("\nSample unknown records:")

    count = 0
    for point in points:
        metadata = (point.payload or {}).get("metadata", {})

        if not metadata.get("category"):
            print(metadata)
            count += 1

            if count == 3:
                break


if __name__ == "__main__":
    test_qdrant_metadata()