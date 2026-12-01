"""
Minimal async client for Groq's OpenAI-compatible chat API (https://console.groq.com/docs).

Used by the advisor (llm_service.GroqProvider) and the RAG risk scorer (ml/rag_risk/scorer.py)
when LLM_PROVIDER=groq. Plain httpx, so no extra SDK is needed. Free-tier rate limits (HTTP 429)
are retried after the wait Groq asks for, up to a cap.
"""

import asyncio
from typing import Any, Dict, List, Optional

import httpx

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MAX_RATE_LIMIT_RETRIES = 4
MAX_WAIT_S = 60.0


class GroqError(RuntimeError):
    pass


def _wait_seconds(r: httpx.Response, attempt: int) -> float:
    try:
        return min(float(r.headers.get("retry-after", "")), MAX_WAIT_S)
    except ValueError:
        return min(2.0 ** attempt, MAX_WAIT_S)


async def groq_chat(
    api_key: str,
    model: str,
    messages: List[Dict[str, str]],
    *,
    json_mode: bool = False,
    temperature: float = 0.0,
    seed: Optional[int] = 42,
    timeout: float = 60.0,
    client: Optional[httpx.AsyncClient] = None,
) -> str:
    """Return the assistant message text. Raises GroqError on a missing key or a failed call."""
    if not api_key:
        raise GroqError("GROQ_API_KEY is not set")
    body: Dict[str, Any] = {"model": model, "messages": messages, "temperature": temperature}
    if seed is not None:
        body["seed"] = seed
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if model.startswith("openai/gpt-oss"):
        body["reasoning_effort"] = "low"     # reasoning model: low effort keeps answers fast and cheap
    headers = {"Authorization": f"Bearer {api_key}"}

    own = client is None
    client = client or httpx.AsyncClient()
    try:
        for attempt in range(MAX_RATE_LIMIT_RETRIES + 1):
            r = await client.post(GROQ_URL, json=body, headers=headers, timeout=timeout)
            if r.status_code == 429 and attempt < MAX_RATE_LIMIT_RETRIES:
                await asyncio.sleep(_wait_seconds(r, attempt))
                continue
            if r.status_code >= 400:
                # Groq's error body names the problem (bad key, unknown model); never echo the key
                raise GroqError(f"Groq HTTP {r.status_code}: {r.text[:300]}")
            return r.json()["choices"][0]["message"]["content"] or ""
        raise GroqError("Groq rate limit: retries exhausted")
    except httpx.HTTPError as e:
        raise GroqError(f"Groq request failed: {type(e).__name__}") from e
    finally:
        if own:
            await client.aclose()
