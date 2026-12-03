import json

import pytest

from app.chatbot.classifier import (
    classify_question_async,
    classify_question,
    get_quick_conversation_response,
)
from app.chatbot.service import (
    _contextualize_followup_question,
    _format_response_html,
    generate_general_answer,
    generate_rag_answer,
)


def test_response_is_html_and_removes_unsafe_markup():
    response = _format_response_html(
        '<h2>Project</h2><script>alert("x")</script>'
        '<p onclick="run()">Built by the team &amp; partners.</p>'
    )

    assert response == (
        '<div class="chatbot-response"><h2>Project</h2>'
        "<p>Built by the team &amp; partners.</p></div>"
    )


def test_plain_response_is_wrapped_in_html():
    assert _format_response_html("First line\nSecond line") == (
        '<div class="chatbot-response">'
        "<p>First line<br>Second line</p></div>"
    )


def test_response_removes_blank_lines_and_repeated_breaks():
    assert _format_response_html(
        "<p>First point</p>\n\n<p>Second point</p><br><br><p>Last point</p>"
    ) == (
        '<div class="chatbot-response"><p>First point</p>'
        "<p>Second point</p><br><p>Last point</p></div>"
    )


def test_response_preserves_spaces_between_inline_elements():
    assert _format_response_html(
        "<p><strong>First</strong> <em>second</em></p>"
    ) == (
        '<div class="chatbot-response">'
        "<p><strong>First</strong> <em>second</em></p></div>"
    )


def test_project_developer_question_routes_to_guidance_without_llm(monkeypatch):
    def unexpected_model_call():
        raise AssertionError("Project attribution should not call the classifier LLM")

    monkeypatch.setattr("app.chatbot.classifier.get_chat_model", unexpected_model_call)

    result = classify_question("Who build the project?")

    assert result["category"] == "guidance"
    assert result["supported"] is True


@pytest.mark.asyncio
async def test_project_developer_followup_routes_to_guidance_without_llm(monkeypatch):
    def unexpected_model_call():
        raise AssertionError("Project attribution should not call the classifier LLM")

    monkeypatch.setattr("app.chatbot.classifier.get_chat_model", unexpected_model_call)

    result = await classify_question_async(
        "Who are its developers?",
        conversation_history=[
            {"role": "user", "content": "Tell me about this application."}
        ],
    )

    assert result["category"] == "guidance"
    assert result["supported"] is True


@pytest.mark.asyncio
async def test_tanglish_followup_routes_to_general_without_classifier_llm(
    monkeypatch,
):
    def unexpected_model_call():
        raise AssertionError("Language follow-ups should not be unsupported")

    monkeypatch.setattr("app.chatbot.classifier.get_chat_model", unexpected_model_call)

    result = await classify_question_async(
        "say in thanglish da",
        conversation_history=[
            {"role": "assistant", "content": "<p>Use Email Master to upload.</p>"}
        ],
    )

    assert result["category"] == "general"
    assert result["supported"] is True


@pytest.mark.asyncio
async def test_contextual_followup_keeps_previous_supported_category(monkeypatch):
    def unexpected_model_call():
        raise AssertionError("A clear follow-up should reuse its saved category")

    monkeypatch.setattr("app.chatbot.classifier.get_chat_model", unexpected_model_call)

    result = await classify_question_async(
        "What about this?",
        conversation_history=[
            {
                "role": "user",
                "content": "How do I upload a contact file?",
                "category": "guidance",
            },
            {"role": "assistant", "content": "<p>Use Email Master.</p>"},
            {"role": "user", "content": "Thank you!"},
            {"role": "assistant", "content": "<p>You're welcome.</p>"},
        ],
    )

    assert result["category"] == "guidance"
    assert result["supported"] is True


@pytest.mark.asyncio
async def test_tanglish_user_creation_query_is_normalized_for_retrieval(monkeypatch):
    class FakeModel:
        async def ainvoke(self, messages):
            return type(
                "Response",
                (),
                {
                    "content": json.dumps(
                        {
                            "category": "guidance",
                            "supported": True,
                            "search_query": "How to create a user account",
                        }
                    )
                },
            )()

    monkeypatch.setattr("app.chatbot.classifier.get_chat_model", FakeModel)

    result = await classify_question_async("user epdi create pannurathu")

    assert result["category"] == "guidance"
    assert result["search_query"] == "How to create a user account"


@pytest.mark.asyncio
async def test_rag_uses_normalized_search_query_and_relevant_source_rules(monkeypatch):
    retrieved_queries = []

    def fake_retrieve(question, limit, category):
        retrieved_queries.append((question, limit, category))
        return {
            "retrieved_count": 1,
            "context": "Users page: click Add, complete the fields, then Create User.",
        }

    class FakeModel:
        async def ainvoke(self, prompt):
            assert (
                "user creation question must not receive campaign creation steps"
                in " ".join(prompt.split())
            )
            return type("Response", (), {"content": "<p>Use Create User.</p>"})()

    monkeypatch.setattr(
        "app.chatbot.service.retrieve_knowledge_context",
        fake_retrieve,
    )
    monkeypatch.setattr("app.chatbot.service.get_chat_model", FakeModel)

    await generate_rag_answer(
        question="user epdi create pannurathu",
        category="guidance",
        conversation_history=[],
        search_query="How to create a user account",
    )

    assert retrieved_queries == [
        ("How to create a user account", 5, "guidance")
    ]


def test_rag_followup_search_includes_previous_user_question():
    contextual_question = _contextualize_followup_question(
        "What about this?",
        "guidance",
        [
            {
                "role": "user",
                "content": "How do I upload a contact file?",
                "category": "guidance",
            },
            {"role": "assistant", "content": "<p>Use Email Master.</p>"},
        ],
    )

    assert contextual_question == (
        "How do I upload a contact file?\nFollow-up: What about this?"
    )


@pytest.mark.asyncio
async def test_general_answer_prompt_rephrases_prior_answer_in_tanglish(monkeypatch):
    class FakeModel:
        async def ainvoke(self, prompt):
            assert "Use Email Master to upload." in prompt
            assert "written in Latin letters" in prompt
            return type("Response", (), {"content": "<p>Seri.</p>"})()

    monkeypatch.setattr("app.chatbot.service.get_chat_model", FakeModel)

    response = await generate_general_answer(
        "say in thanglish da",
        [
            {"role": "assistant", "content": "Use Email Master to upload."},
        ],
    )

    assert response == "<p>Seri.</p>"


@pytest.mark.parametrize(
    "question",
    [
        "Thank you!",
        "I don't want any help for this.",
        "My name is Sumit Kumar.",
        "What is my name?",
    ],
)
def test_social_and_name_messages_route_to_general_without_llm(
    monkeypatch,
    question,
):
    def unexpected_model_call():
        raise AssertionError("Conversational messages should not call the classifier LLM")

    monkeypatch.setattr("app.chatbot.classifier.get_chat_model", unexpected_model_call)

    result = classify_question(question)

    assert result["category"] == "general"
    assert result["supported"] is True


def test_quick_conversation_responses_cover_thanks_and_name_introduction():
    assert get_quick_conversation_response("Thank you!") == (
        "You're welcome! Let me know if there's anything else I can help with."
    )
    assert get_quick_conversation_response("My name is Alex.") == (
        "Nice to meet you, Alex! I'll keep that in mind during this conversation."
    )
    assert get_quick_conversation_response(
        "I don't want any help for this."
    ) == "Understood, no problem. Let me know if you need help later."
