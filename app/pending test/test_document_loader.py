from app.chatbot.document_loader import load_pdf


def test_pdf_loader():
    file_path = input("Enter PDF file path: ").strip().strip('"')

    documents = load_pdf(file_path)

    print(f"\nExtracted pages: {len(documents)}")

    for document in documents[:3]:
        print("\n" + "=" * 50)
        print("Source:", document.metadata["source"])
        print("Page:", document.metadata["page_number"])
        print("Content:")
        print(document.page_content[:1000])


if __name__ == "__main__":
    test_pdf_loader()