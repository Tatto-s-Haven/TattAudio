"""Optional local LLM script generator via Ollama."""

from __future__ import annotations

import httpx

from app.config import OLLAMA_MODEL, OLLAMA_URL

SYSTEM_PROMPT = (
    "You are a concise voice-script writer. Write natural spoken dialogue using ONLY "
    "these two line prefixes:\n"
    "[NARRATOR] <line for the fast narrator voice>\n"
    "[CLONE] <line for the expressive cloned character voice>\n"
    "Output 4 to 8 short lines total. No markdown, no stage directions, no extra commentary."
)


async def generate_hybrid_script(topic: str, model: str | None = None) -> str:
    """Ask local Ollama to generate a [NARRATOR] / [CLONE] script."""
    target_model = model or OLLAMA_MODEL
    payload = {
        "model": target_model,
        "system": SYSTEM_PROMPT,
        "prompt": f"Topic: {topic}",
        "stream": False,
    }
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(f"{OLLAMA_URL}/api/generate", json=payload)
        resp.raise_for_status()
        data = resp.json()
        return str(data.get("response", "")).strip()


async def check_ollama_available() -> bool:
    """Return True if a local Ollama server is reachable."""
    try:
        async with httpx.AsyncClient(timeout=1.5) as client:
            resp = await client.get(f"{OLLAMA_URL}/api/tags")
            return resp.status_code == 200
    except Exception:
        return False
