import os
from functools import lru_cache

from langchain_qdrant import QdrantVectorStore
from app.chatbot.embeddings import get_embeddings_model
from app.core.config import settings
from qdrant_client import QdrantClient
from uuid import uuid5, NAMESPACE_URL

from langchain_core.documents import Document
from qdrant_client import models

# def get_vector_store() -> QdrantVectorStore:
#     return QdrantVectorStore(
#         client=None,  # Use default client
#         collection_name=os.getenv("QDRANT_COLLECTION_NAME", "email_campaigns"),
#         embeddings=get_embeddings_model(),
#         url=os.getenv("QDRANT_URL", "http://localhost:6333"),
#         api_key=os.getenv("QDRANT_API_KEY", None),
#     )

@lru_cache(maxsize=1)
def get_qdrant_client() -> QdrantClient:
    return QdrantClient(
        url=settings.QDRANT_URL,
        api_key=settings.QDRANT_API_KEY,
        timeout=150,
    )


@lru_cache(maxsize=1)
def get_vector_store() -> QdrantVectorStore:
    return QdrantVectorStore(
        client=get_qdrant_client(),
        collection_name=settings.QDRANT_COLLECTION_NAME,
        embedding=get_embeddings_model(),
    )

def ingest_documents(documents: list[Document]) ->list[str]:
    """
    Insert or update document chunks in Qdrant.
    Deterministic IDs prevent duplicate chunks during re-ingestion.
    """

    if not documents:
        raise ValueError("No documents chunks provided for ingestion.")

    vector_store = get_vector_store()

    document_ids = []

    for index,document in enumerate(documents):
        metadata = document.metadata

        source = metadata.get("source", "unknown")
        file_name = metadata.get(
            "file_name",
            os.path.basename(source)
        )
        page_number = metadata.get("page_number",metadata.get("page", 0))
        chunk_index = metadata.get("chunk_index", index)
        category = metadata.get("category", "general")

        metadata.update({
            "source": source,
            "file_name": file_name,
            "page_number" : page_number,
            "chunk_index" : chunk_index,
            "category": category
        })

        

        # Generate a stable ID for each chunk

        unique_key =(
            f"{category}|{source}|{file_name}|{page_number}|{chunk_index}"
        )

        document_id = str(
            uuid5(NAMESPACE_URL, unique_key)
        )

        document_ids.append(document_id)


    vector_store.add_documents(
        documents=documents,
        ids=document_ids,
        batch_size=16,
    )

    return document_ids


def delete_source_documents(source: str, category: str | None = None) -> int:
    """
    Delete all stored chunks for a document source.
    """
    client = get_qdrant_client()
    collection_name = settings.QDRANT_COLLECTION_NAME

    if not client.collection_exists(collection_name):
        return 0

    client.create_payload_index(
        collection_name=collection_name,
        field_name="metadata.source",
        field_schema=models.PayloadSchemaType.KEYWORD,
        wait=True,
    )

    conditions = [
        models.FieldCondition(
            key="metadata.source",
            match=models.MatchValue(value=source),
        )
    ]
    if category:
        conditions.append(
            models.FieldCondition(
                key="metadata.category",
                match=models.MatchValue(value=category),
            )
        )

    result = client.delete(
        collection_name=collection_name,
        points_selector=models.FilterSelector(
            filter=models.Filter(must=conditions)
        ),
        wait=True,
    )

    return getattr(result, "status", 0) if isinstance(result, int) else 0

def search_documents(
    query: str,
    limit: int = 5,
    category: str | None = None,
):
    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if limit < 1:
        raise ValueError("Search limit must be greater than zero.")

    if category not in {None, "guidance", "troubleshooting"}:
        raise ValueError("Invalid document category.")

    vector_store = get_vector_store()

    search_filter = None

    if category:
        search_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="metadata.category",
                    match=models.MatchValue(value=category),
                )
            ]
        )

    return vector_store.similarity_search_with_score(
        query=query.strip(),
        k=limit,
        filter=search_filter,
    )


def reset_knowledge_collection() -> None:
    client = get_qdrant_client()
    collection_name = settings.QDRANT_COLLECTION_NAME

    # Delete the existing collection
    if client.collection_exists(collection_name):
        client.delete_collection(collection_name=collection_name)
        print("Existing collection deleted.")

    # Create a fresh collection with 384-dimensional vectors
    client.create_collection(
        collection_name=collection_name,
        vectors_config=models.VectorParams(
            size=384,
            distance=models.Distance.COSINE,
        ),
    )

    print("Fresh Qdrant collection created.")


def create_category_index() -> None:
    client = get_qdrant_client()

    client.create_payload_index(
        collection_name=settings.QDRANT_COLLECTION_NAME,
        field_name="metadata.category",
        field_schema=models.PayloadSchemaType.KEYWORD,
        wait=True,
    )

    print("Category payload index created successfully.")