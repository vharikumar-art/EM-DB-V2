from app.chatbot.qdrant_store import get_vector_store


def test_vector_store():
    vector_store = get_vector_store()

    print("\nQdrant vector store initialized successfully!")
    print("Collection:", vector_store.collection_name)


if __name__ == "__main__":
    test_vector_store()