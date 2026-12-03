from app.chatbot.service import retrieve_knowledge_context


def test_category_retrieval():
    questions = [
        (
            "How do I create an email campaign?",
            "guidance",
        ),
        (
            "Why are my campaign emails failing to send?",
            "troubleshooting",
        ),
    ]

    for question, category in questions:
        result = retrieve_knowledge_context(
            question=question,
            limit=5,
            category=category,
        )

        print(f"\nQuestion: {question}")
        print("Category:", category)
        print("Retrieved:", result["retrieved_count"])

        for source in result["sources"]:
            print(source)


if __name__ == "__main__":
    test_category_retrieval()