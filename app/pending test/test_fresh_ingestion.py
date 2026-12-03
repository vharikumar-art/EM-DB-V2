from app.chatbot.qdrant_store import reset_knowledge_collection
from app.chatbot.service import ingest_knowledge_documents


def test_fresh_ingestion():
    print("\nResetting Qdrant collection...")
    reset_knowledge_collection()

    print("\nIngesting fresh documents...")

    result = ingest_knowledge_documents([
        ("app/chatbot/documents/user_guide.pdf", "guidance"),
        ("app/chatbot/documents/troubleshooting_guide.pdf", "troubleshooting"),
    ])

    print("\nIngestion result:")
    print(result)


if __name__ == "__main__":
    test_fresh_ingestion()