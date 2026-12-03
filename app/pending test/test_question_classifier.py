from app.chatbot.classifier import classify_question


def test_question_classifier():
    questions = [
        "How do I create an email campaign?",
        "Why are my campaign emails failing to send?",
        "What is artificial intelligence?",
        "Who won the football world cup?",
        "Improve this email template with minimal changes."
        "Make this email more professional."
        "Rewrite this email to sound natural and friendly."
        "Suggest five alternative subject lines."
    ]

    for question in questions:
        result = classify_question(question)

        print("\nQuestion:", result["question"])
        print("Category:", result["category"])
        print("Supported:", result["supported"])


if __name__ == "__main__":
    test_question_classifier()