from app.chatbot.document_loader import load_pdf
from app.chatbot.chunker import split_documents


def test_categorized_documents():

    pdf_documents = [
        (
            "app/chatbot/documents/user_guide.pdf",
            "guidance",
        ),
        (
            "app/chatbot/documents/troubleshooting_guide.pdf",
            "troubleshooting",
        ),
    ]

    documents = []

    for pdf_path, category in pdf_documents:

        loaded_documents = load_pdf(pdf_path)

        for document in loaded_documents:
            document.metadata["category"] = category

        documents.extend(loaded_documents)

    chunks = split_documents(documents)

    print("\nTotal pages:", len(documents))
    print("Total chunks:", len(chunks))

    for category in ["guidance", "troubleshooting"]:

        category_chunks = [
            chunk for chunk in chunks
            if chunk.metadata.get("category") == category
        ]

        print(f"\n{category.upper()}:")
        print("Chunks:", len(category_chunks))

        if category_chunks:
            print("Sample metadata:", category_chunks[0].metadata)


if __name__ == "__main__":
    test_categorized_documents()