"""Groq client and Groq -> Ollama fallback, with a fake HTTP transport (no network, no key)."""

import json

import httpx
import pytest

import backend.services.groq_client as gc
from backend.services.groq_client import GroqError, groq_chat
from backend.services.llm_service import LLMService
from ml.rag_risk import scorer


def fake_client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.asyncio
async def test_groq_chat_sends_json_mode_and_reads_reply():
    seen = {}

    def handler(req):
        seen["auth"] = req.headers["authorization"]
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"risk": 0.2}'}}]})

    async with fake_client(handler) as c:
        text = await groq_chat("k123", "openai/gpt-oss-120b", [{"role": "user", "content": "json please"}],
                               json_mode=True, client=c)
    assert text == '{"risk": 0.2}'
    assert seen["auth"] == "Bearer k123"
    assert seen["body"]["response_format"] == {"type": "json_object"}
    assert seen["body"]["reasoning_effort"] == "low" and seen["body"]["temperature"] == 0.0


@pytest.mark.asyncio
async def test_groq_chat_retries_after_rate_limit(monkeypatch):
    calls = []

    async def no_sleep(_):
        calls.append("slept")
    monkeypatch.setattr(gc.asyncio, "sleep", no_sleep)

    def handler(req):
        if len(calls) == 0:
            return httpx.Response(429, headers={"retry-after": "1"})
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    async with fake_client(handler) as c:
        assert await groq_chat("k", "llama-3.3-70b-versatile", [], client=c) == "ok"
    assert calls == ["slept"]


@pytest.mark.asyncio
async def test_groq_chat_errors_are_clear_and_never_echo_the_key():
    with pytest.raises(GroqError, match="GROQ_API_KEY is not set"):
        await groq_chat("", "m", [])
    async with fake_client(lambda req: httpx.Response(401, json={"error": "invalid api key"})) as c:
        with pytest.raises(GroqError) as e:
            await groq_chat("secret-key-value", "m", [], client=c)
    assert "401" in str(e.value) and "secret-key-value" not in str(e.value)


@pytest.mark.asyncio
async def test_advisor_falls_back_to_ollama_when_groq_fails(monkeypatch):
    monkeypatch.setattr("backend.services.llm_service.get_settings", lambda: type("S", (), {
        "LLM_PROVIDER": "groq", "GROQ_API_KEY": "", "GROQ_MODEL": "openai/gpt-oss-120b",
        "LLM_FALLBACK_TO_OLLAMA": True, "OLLAMA_BASE_URL": "http://x", "OLLAMA_MODEL": "qwen2.5:7b",
    })())
    svc = LLMService()

    async def ollama_generate(system, user):
        return "advice from ollama"
    monkeypatch.setattr(svc.fallback, "generate", ollama_generate)
    monkeypatch.setattr(svc.fallback, "is_available", lambda: True)

    assert await svc.generate_response("sys", "user") == "advice from ollama"
    info = svc.get_info()
    assert info["provider"] == "ollama" and info["fallback_from"] == "groq"


@pytest.mark.asyncio
async def test_risk_scorer_falls_back_and_records_the_model_used(monkeypatch):
    class FakeRag:
        async def retrieve(self, crop_id, query, k=5):
            return [{"chunk_id": "c1", "content": "Humidity above 85% favours leaf mold.", "references": ["ref"]}]
    monkeypatch.setattr(scorer, "get_rag_service", lambda: FakeRag())

    used = []

    async def fake_ask(client, model, base_url, prompt, provider="ollama", api_key=""):
        used.append((provider, model))
        if provider == "groq":
            raise GroqError("offline")
        return {"risk": 0.4, "likely_diseases": [], "evidence": [{"chunk_id": "c1", "reason": "humid"}],
                "readings_cited": {"humidity_pct": 90.0}}
    monkeypatch.setattr(scorer, "ask", fake_ask)

    readings = {"temperature_c": 24.0, "humidity_pct": 90.0, "soil_moisture_pct": 55.0,
                "humidity_mean_3": 88.0, "humidity_max_3": 92.0, "hours_humid_proxy_3": 2.0}
    r = await scorer.score(readings, "flowering", provider="groq", model="openai/gpt-oss-120b",
                           api_key="k", fallback_model="qwen2.5:7b", client=httpx.AsyncClient())
    assert used == [("groq", "openai/gpt-oss-120b"), ("ollama", "qwen2.5:7b")]
    assert r.grounded and r.score == 0.4 and (r.provider, r.model) == ("ollama", "qwen2.5:7b")
