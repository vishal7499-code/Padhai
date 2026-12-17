"""Gemini helpers: embeddings (and later, answers). Uses the REST API through httpx."""
import math
import os
import time

import httpx
from dotenv import load_dotenv

load_dotenv()

BASE = "https://generativelanguage.googleapis.com/v1beta/models"
EMBED_MODEL = os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001")
EMBED_DIMS = 768   # must match Vector(768) in models.py
BATCH = 20         # texts per request (small batches stay under the free per-minute limit)


class AIError(Exception):
    """Raised when Gemini cannot be reached or refuses the request."""


def _key() -> str:
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise AIError("GEMINI_API_KEY is missing in api/.env")
    return key


def _retry_seconds(res: httpx.Response, attempt: int) -> float:
    """How long to wait before trying again. Google often says exactly (retryDelay)."""
    try:
        for detail in res.json().get("error", {}).get("details", []):
            delay = detail.get("retryDelay")  # e.g. "37s"
            if delay:
                return min(float(delay.rstrip("s")) + 2, 90)
    except Exception:
        pass
    return min(15 * attempt, 60)  # 15 s, 30 s, 45 s, 60 s


def _quota_info(res: httpx.Response) -> str:
    """Which limit was hit (per minute or per day), from Google's error details."""
    try:
        for detail in res.json().get("error", {}).get("details", []):
            for v in detail.get("violations", []):
                return f"{v.get('quotaMetric', '')} {v.get('quotaId', '')} limit={v.get('quotaValue', '?')}"
    except Exception:
        pass
    return res.text[:200]


def _post(url: str, body: dict) -> dict:
    """POST to Gemini. Waits and retries when Google is busy or a per-minute limit is hit."""
    attempts = 6
    for attempt in range(1, attempts + 1):
        res = httpx.post(url, json=body, headers={"x-goog-api-key": _key()}, timeout=60)
        if res.status_code == 200:
            return res.json()
        busy = res.status_code == 429 or res.status_code >= 500
        if res.status_code == 429 and "PerDay" in _quota_info(res):
            print(f"Gemini 429 daily limit reached: {_quota_info(res)}", flush=True)
            raise AIError("Gemini's free daily limit is used up. Try again tomorrow or use another API key.")
        if busy and attempt < attempts:
            wait = _retry_seconds(res, attempt)
            print(f"Gemini {res.status_code}: {_quota_info(res)} -> waiting {wait:.0f} s (try {attempt}/{attempts})", flush=True)
            time.sleep(wait)
            continue
        print(f"Gemini {res.status_code}: {_quota_info(res)}", flush=True)
        raise AIError(f"Gemini error {res.status_code}")
    raise AIError("Gemini is busy. Try again later.")


def _normalize(v: list[float]) -> list[float]:
    """Unit length, so cosine distance works correctly with 768 dimensions."""
    length = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / length for x in v]


def embed_texts(texts: list[str], task: str = "RETRIEVAL_DOCUMENT") -> list[list[float]]:
    """Embeds many texts. task: RETRIEVAL_DOCUMENT for notes, RETRIEVAL_QUERY for questions."""
    vectors: list[list[float]] = []
    for i in range(0, len(texts), BATCH):
        batch = texts[i : i + BATCH]
        body = {
            "requests": [
                {
                    "model": f"models/{EMBED_MODEL}",
                    "content": {"parts": [{"text": t[:8000]}]},
                    "taskType": task,
                    "outputDimensionality": EMBED_DIMS,
                }
                for t in batch
            ]
        }
        data = _post(f"{BASE}/{EMBED_MODEL}:batchEmbedContents", body)
        print(f"  embedded {min(i + BATCH, len(texts))}/{len(texts)}", flush=True)
        for item in data.get("embeddings", []):
            values = item.get("values") or []
            if len(values) != EMBED_DIMS:
                raise AIError("Unexpected embedding size")
            vectors.append(_normalize(values))
    if len(vectors) != len(texts):
        raise AIError("Some embeddings are missing")
    return vectors


def embed_query(question: str) -> list[float]:
    return embed_texts([question], task="RETRIEVAL_QUERY")[0]


# ---------- Answers ----------

ANSWER_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


def generate_json(system: str, prompt: str, max_tokens: int = 2048) -> dict:
    """Asks Gemini for a reply in JSON and returns it as a Python dict."""
    import json

    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2, "maxOutputTokens": max_tokens},
    }
    data = _post(f"{BASE}/{ANSWER_MODEL}:generateContent", body)
    parts = (data.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        raise AIError("The AI gave an unclear reply. Please ask again.")


def chat_with_tools(system: str, contents: list[dict], tools: list[dict]) -> dict:
    """One turn of a tool-using conversation. Returns the model's message (it may ask to call tools)."""
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": contents,
        "tools": tools,
        "generationConfig": {"temperature": 0.2},
    }
    data = _post(f"{BASE}/{ANSWER_MODEL}:generateContent", body)
    content = (data.get("candidates") or [{}])[0].get("content") or {}
    content.setdefault("role", "model")
    content.setdefault("parts", [])
    return content
