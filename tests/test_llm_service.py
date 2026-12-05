import pytest
import respx
from httpx import Response
from app.services.llm_service import LLMService


@pytest.fixture
def llm_service(monkeypatch):
    monkeypatch.setattr("app.services.llm_service.settings.openrouter_api_key", "test-key")
    monkeypatch.setattr("app.services.llm_service.settings.openrouter_model", "test-model")
    return LLMService()


@respx.mock
async def test_analyze_message_add(llm_service):
    route = respx.post("https://openrouter.ai/api/v1/chat/completions").mock(
        return_value=Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"action": "add", "items": ["pollo", "aceite"], "message": "Añadido", "needs_clarification": false, "clarification_options": []}'
                        }
                    }
                ]
            },
        )
    )

    result = await llm_service.analyze_message("Necesito pollo y aceite")
    assert result["action"] == "add"
    assert "pollo" in result["items"]
    assert "aceite" in result["items"]
    assert route.called


@respx.mock
async def test_analyze_message_remove(llm_service):
    respx.post("https://openrouter.ai/api/v1/chat/completions").mock(
        return_value=Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"action": "remove", "items": ["aceite"], "message": "Eliminado", "needs_clarification": false, "clarification_options": []}'
                        }
                    }
                ]
            },
        )
    )

    result = await llm_service.analyze_message("Quita el aceite")
    assert result["action"] == "remove"
    assert result["items"] == ["aceite"]


@respx.mock
async def test_analyze_message_clarify(llm_service):
    respx.post("https://openrouter.ai/api/v1/chat/completions").mock(
        return_value=Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"action": "clarify", "items": [], "message": "¿Qué tipo de pollo?", "needs_clarification": true, "clarification_options": ["pollo entero", "pechuga"]}'
                        }
                    }
                ]
            },
        )
    )

    result = await llm_service.analyze_message("pollo")
    assert result["action"] == "clarify"
    assert result["needs_clarification"] is True


@respx.mock
async def test_analyze_message_invalid_json(llm_service):
    respx.post("https://openrouter.ai/api/v1/chat/completions").mock(
        return_value=Response(
            200,
            json={
                "choices": [
                    {"message": {"content": "esto no es json"}}
                ]
            },
        )
    )

    result = await llm_service.analyze_message("test")
    assert result["action"] == "list"
    assert "no entendí" in result["message"]
