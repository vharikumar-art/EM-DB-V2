
from app.chatbot.email_improvement import improve_email_content


def test_email_conversation():

    # First interaction: initial email
    original_email = """
    We are providing best services for your business.
    Contact us immediately to know more about our services.
    """

    first_result = improve_email_content(
        user_message="Improve this email and make it professional.",
        current_email=original_email,
        current_subject="Special Offer",
        original_email=original_email,
    )

    print("\nFirst Response:")
    print("Subject:", first_result["subject"])
    print("Email Content:", first_result["email_content"])
    print("Explanation:", first_result["explanation"])

    # Second interaction: follow-up instruction
    conversation_history = [
        {
            "role": "user",
            "content": "Improve this email and make it professional.",
        },
        {
            "role": "assistant",
            "content": (
                    f"Subject: {first_result['subject']}\n"
                    f"Email: {first_result['email_content']}"
                    ),
        },
    ]

    second_result = improve_email_content(
        user_message="Make it shorter.",
        current_email=first_result["email_content"],
        current_subject=first_result["subject"],
        conversation_history=conversation_history,
        original_email=original_email,
    )

    print("\nSecond Response:")
    print(second_result["email_content"])


if __name__ == "__main__":
    test_email_conversation()
