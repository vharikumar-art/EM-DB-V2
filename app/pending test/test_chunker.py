from app.chatbot.document_loader import load_pdf
from app.chatbot.chunker import split_documents




def test_chunker():
    file_path = input("Enter PDF file path: ").strip().strip('"')

    documents = load_pdf(file_path)
    chunks = split_documents(documents)

    print(f"\nOriginal pages extracted: {len(documents)}")
    print(f"Total chunks generated: {len(chunks)}")

    for chunk in chunks[:5]:
        print("\n" + "=" * 60)
        print("Source:", chunk.metadata["source"])
        print("Page:", chunk.metadata["page_number"])
        print("Chunk:", chunk.metadata["chunk_index"])
        print("Start index:", chunk.metadata.get("start_index"))
        print("Content:")
        print(chunk.page_content[:500])


if __name__ == "__main__":
    test_chunker()