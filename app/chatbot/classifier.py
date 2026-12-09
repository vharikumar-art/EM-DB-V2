
import json
import re

from app.chatbot.chain import ainvoke_chat_model, invoke_chat_model


_PROJECT_REFERENCE = re.compile(
    r"\b(project|application|app|system|platform|ems|software)\b",
    re.IGNORECASE,
)
_PROJECT_ATTRIBUTION = re.compile(
    r"\b(developer|developers|development team|creator|author|authored)\b",
    re.IGNORECASE,
)
_WHO_CREATED_PROJECT = re.compile(
    r"\bwho\b.{0,80}\b(build|builds|built|develop|develops|developed|"
    r"create|creates|created|make|makes|made|author|authored)\b",
    re.IGNORECASE,
)
_EMAIL_REFERENCE = re.compile(r"\b(email|template|campaign)\b", re.IGNORECASE)
_GREETING = re.compile(
    r"^(?:h+i{1,3}|h+e+l+o+|h+a+l+o+|h+o+l+o+|h+l+o+|h+e+y+|hola|"
    r"good morning|good afternoon|good evening)"
    r"(?: there)?[.! ]*$",
    re.IGNORECASE,
)
_THANKS = re.compile(
    r"^(?:thanks|thank you|thx|many thanks|thanks a lot|"
    r"thank you so much|i appreciate it)[.! ]*$",
    re.IGNORECASE,
)
_DECLINE_HELP = re.compile(
    r"^(?:no[, ]+)?i\s+(?:do\s+not|don['’]?t)\s+"
    r"(?:want|need)\s+(?:any\s+)?help"
    r"(?:\s+(?:with|for)\s+(?:this|that|it))?[.! ]*$",
    re.IGNORECASE,
)
_NAME_INTRODUCTION = re.compile(
    r"^(?:my name is|call me)\s+[\w'-]+(?:\s+[\w'-]+){0,3}[.! ]*$",
    re.IGNORECASE,
)
_NAME_QUESTION = re.compile(
    r"\b(?:what(?:'s| is) my name|do you remember my name|"
    r"tell me my name|about my name)\b",
    re.IGNORECASE,
)
_LANGUAGE_REWRITE = re.compile(
    r"\b(?:say+|write|translate|convert|rewrite|reply|respond|explain|tell)\b"
    r".{0,80}\b(?:in|as|using)\s+"
    r"(?:tanglish|thanglish|tamil|english|hindi|telugu|kannada|malayalam)\b"
    r"|\b(?:tanglish|thanglish)\b",
    re.IGNORECASE,
)
_SCOPE_REFUSAL = (
    "I can help with MailEngine features and troubleshooting, email drafting, "
    "and brief greetings."
)
_CONTEXTUAL_FOLLOWUP = re.compile(
    r"^(?:and\s+)?(?:what about (?:it|this|that)|how about (?:it|this|that)|"
    r"why(?:\s+(?:is|does|did)\s+(?:it|that))?|how so|tell me more|"
    r"more details|explain (?:more|it|this|that)|"
    r"can you (?:explain|elaborate|clarify)(?: more| it| this| that)?|"
    r"what(?: should i do)? next|what next|"
    r"it still (?:does not|doesn't|is not|isn't|fails|failed|happens|happening)|"
    r"still (?:not working|happening|failing)|same issue|continue|go on|"
    r"try again|do that|make it (?:shorter|simpler|clearer|more detailed))"
    r"[.!? ]*$",
    re.IGNORECASE,
)
_ALLOWED_CATEGORIES = {
    "guidance",
    "troubleshooting",
    "general",
    "unsupported",
    "email_improvement",
}


def get_quick_conversation_response(question: str) -> str | None:
    if _DECLINE_HELP.fullmatch(question.strip()):
        return "Understood, no problem. Let me know if you need help later."
    if _THANKS.fullmatch(question.strip()):
        return "You're welcome! Let me know if there's anything else I can help with."
    if _GREETING.fullmatch(question.strip()):
        return "Hello! How can I help you today?"

    match = re.fullmatch(
        r"(?:my name is|call me)\s+([\w'-]+(?:\s+[\w'-]+){0,3})[.! ]*",
        question.strip(),
        re.IGNORECASE,
    )
    if match:
        return (
            f"Nice to meet you, {match.group(1).strip()}! "
            "I'll keep that in mind during this conversation."
        )
    return None


def _is_personal_conversation_message(question: str) -> bool:
    return bool(
        _GREETING.fullmatch(question.strip())
        or _THANKS.fullmatch(question.strip())
        or _DECLINE_HELP.fullmatch(question.strip())
        or _NAME_INTRODUCTION.fullmatch(question.strip())
        or _NAME_QUESTION.search(question)
    )


def _is_project_attribution_question(
    question: str,
    conversation_history: list[dict] | None = None,
) -> bool:
    if _EMAIL_REFERENCE.search(question):
        return False

    recent_user_context = " ".join(
        message.get("content", "")
        for message in (conversation_history or [])[-6:]
        if message.get("role") == "user"
    )
    combined_context = f"{question} {recent_user_context}"
    return bool(
        (
            _PROJECT_ATTRIBUTION.search(question)
            or _WHO_CREATED_PROJECT.search(question)
        )
        and _PROJECT_REFERENCE.search(combined_context)
    )


def _is_language_rewrite_followup(
    question: str,
    conversation_history: list[dict] | None = None,
) -> bool:
    history = conversation_history or []
    previous_user_message = next(
        (message for message in reversed(history) if message.get("role") == "user"),
        None,
    )
    previous_assistant_message = next(
        (
            message
            for message in reversed(history)
            if message.get("role") == "assistant"
        ),
        None,
    )
    has_previous_answer = bool(
        previous_assistant_message
        and previous_assistant_message.get("content", "").strip()
    )
    return bool(
        has_previous_answer
        and previous_user_message
        and (
            previous_user_message.get("category")
            in {"guidance", "troubleshooting", "email_improvement"}
            or (
                previous_user_message.get("category") == "unsupported"
                and previous_assistant_message
                and _SCOPE_REFUSAL.casefold()
                in previous_assistant_message.get("content", "").casefold()
            )
        )
        and _LANGUAGE_REWRITE.search(question)
    )


def is_conversational_message(
    question: str,
    conversation_history: list[dict] | None = None,
) -> bool:
    return bool(
        _is_personal_conversation_message(question)
        or _is_language_rewrite_followup(question, conversation_history)
    )


def is_contextual_followup(question: str) -> bool:
    return bool(_CONTEXTUAL_FOLLOWUP.fullmatch(question.strip()))


def _previous_category(conversation_history: list[dict] | None) -> str | None:
    for message in reversed(conversation_history or []):
        category = message.get("category")
        if message.get("role") == "user" and category in _ALLOWED_CATEGORIES:
            return category
    return None


def _classification_messages(
    question: str,
    conversation_history: list[dict] | None = None,
) -> list[tuple[str, str]]:
    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    conversation_history = conversation_history or []

    history_text = "\n".join(
        f"{message['role']}: {message['content']}"
        for message in conversation_history[-20:]
        if message.get("role") in {"user", "assistant"}
    )

    system_prompt = """
You are an intent classification assistant for an Email Marketing Management System.

Your task is to understand the user's intent and classify their question into exactly ONE of these categories:

1. guidance
Use for questions about the Email Marketing Management System, including
campaigns, contacts, users and roles, account creation, profiles, templates,
uploads, reports, settings, and application workflows. Also use guidance for
facts about this specific
project that are documented in its user guide, including who built or
developed it, the development team or organization, and project details.
These project-specific questions must be answered from the user guide, not
as general software-development questions.

2. troubleshooting
Use when the user reports an application error, failure, unexpected behaviour, or asks how to resolve an issue within the Email Marketing Management System.

3. general
Use ONLY for brief social conversation: greetings, thanks, introductions,
polite declines of help, and questions about personal details the user shared
in this conversation. Do not use for technical explanations, programming,
code examples, SMTP lessons, study notes, or general educational questions.

4. email_improvement
Use when the user wants to create, rewrite, improve, modify, personalize, shorten, expand, or optimize email content or email templates.

5. unsupported
Use for general knowledge, learning, programming, code-writing, SMTP
education, or any other request outside this application's features and
email-drafting assistance.

CONVERSATION CONTEXT RULES:

- Consider the recent conversation history when classifying the latest question.
- Classify based on the user's latest intent, not automatically based on the previous category.
- Never replace the subject or action in the latest question with a topic from an earlier turn.
- The search_query must preserve the main subject and action from the latest question. Translate Tamil or Tanglish into concise English for searching the application guide.
- If the latest message is a follow-up instruction, use previous messages to understand its meaning.
- If the previous conversation was about improving email content and the user says "make it shorter", "change the tone", or "try again", classify as email_improvement.
- If the previous conversation was about an application error and the user says "it is still happening" or "what should I do next", classify as troubleshooting.
- If the user starts a completely new topic, classify based on the new question.
- Do not assume every follow-up belongs to the previous category.

CLASSIFICATION RULES:

- Understand the complete meaning and intention of the user's latest question.
- Do not classify based only on individual keywords.
- If the user provides email content and asks to rewrite, improve, modify, or optimize it, classify as email_improvement.
- If the user asks how to use an email template feature inside the application, classify as guidance.
- If the user reports an error while creating or sending an email campaign, classify as troubleshooting.
- If the user asks about SMTP, programming, code, or other technical topics
  generally rather than about a MailEngine feature, classify as unsupported.
- Do not generate answers, rewrite email content, or provide explanations.
- Your only responsibility is intent classification.
- Always return valid JSON.
- Never include Markdown, code fences, or additional text outside the JSON.

OUTPUT FORMAT:

{
    "category": "one_of_the_allowed_categories",
    "supported": true,
    "search_query": "concise English query preserving the latest request"
}

For unsupported questions:

{
    "category": "unsupported",
    "supported": false,
    "search_query": "concise English query preserving the latest request"
}
"""

    return [
        ("system", system_prompt),
        (
            "human",
            f"""
Recent conversation history:
{history_text if history_text else "No previous conversation."}

Latest user question:
{question.strip()}

Classify only the latest user question using the conversation history when necessary.
"""
        ),
    ]


def _validate_classification(question: str, response) -> dict:
    try:
        classification = json.loads(response.content)
    except (json.JSONDecodeError, TypeError):
        raise ValueError("Groq returned an invalid JSON classification.")

    category = classification.get("category")
    supported = classification.get("supported")
    search_query = classification.get("search_query")

    if category not in _ALLOWED_CATEGORIES:
        raise ValueError("Groq returned an invalid category.")

    if not isinstance(supported, bool):
        raise ValueError("Invalid supported value from Groq.")

    if (category == "unsupported" and supported) or (
        category != "unsupported" and not supported
    ):
        raise ValueError("Inconsistent category and supported values.")
    if not isinstance(search_query, str) or not search_query.strip():
        raise ValueError("Groq returned an invalid search query.")

    return {
        "question": question,
        "category": category,
        "supported": supported,
        "search_query": search_query.strip(),
    }


def _enforce_chatbot_scope(classification: dict) -> dict:
    if classification["category"] == "general":
        classification = {
            **classification,
            "category": "unsupported",
            "supported": False,
        }
    return classification


def classify_question(
    question: str,
    conversation_history: list[dict] | None = None,
) -> dict:
    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")
    if _is_project_attribution_question(question, conversation_history):
        return {
            "question": question,
            "category": "guidance",
            "supported": True,
            "search_query": question,
        }
    if _is_personal_conversation_message(question):
        return {
            "question": question,
            "category": "general",
            "supported": True,
            "search_query": question,
        }
    if _is_language_rewrite_followup(question, conversation_history):
        return {
            "question": question,
            "category": "general",
            "supported": True,
            "search_query": question,
        }
    if is_contextual_followup(question):
        previous_category = _previous_category(conversation_history)
        if previous_category:
            return {
                "question": question,
                "category": previous_category,
                "supported": previous_category != "unsupported",
                "search_query": question,
            }

    response = invoke_chat_model(
        _classification_messages(question, conversation_history)
    )
    return _enforce_chatbot_scope(_validate_classification(question, response))


async def classify_question_async(
    question: str,
    conversation_history: list[dict] | None = None,
) -> dict:
    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")
    if _is_project_attribution_question(question, conversation_history):
        return {
            "question": question,
            "category": "guidance",
            "supported": True,
            "search_query": question,
        }
    if _is_personal_conversation_message(question):
        return {
            "question": question,
            "category": "general",
            "supported": True,
            "search_query": question,
        }
    if _is_language_rewrite_followup(question, conversation_history):
        return {
            "question": question,
            "category": "general",
            "supported": True,
            "search_query": question,
        }
    if is_contextual_followup(question):
        previous_category = _previous_category(conversation_history)
        if previous_category:
            return {
                "question": question,
                "category": previous_category,
                "supported": previous_category != "unsupported",
                "search_query": question,
            }

    response = await ainvoke_chat_model(
        _classification_messages(question, conversation_history)
    )
    return _enforce_chatbot_scope(_validate_classification(question, response))
