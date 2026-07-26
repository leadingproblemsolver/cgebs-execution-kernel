"""Optional read-only OpenAI critique adapter.

The deterministic kernel remains authoritative. Model output is printed for review and
cannot mutate block lifecycle state or execute commands.
"""
from __future__ import annotations
import json
import os
import urllib.error
import urllib.request


def critique(block: dict, model: str | None = None) -> str:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set")
    payload = {
        "model": model or os.environ.get("OPENAI_MODEL", "gpt-5"),
        "store": False,
        "input": (
            "Review this execution block only for missing proof, contradictory "
            "constraints, scope-expansion risk, and an imprecise continuation point. "
            "Do not broaden the project.\n\n" + json.dumps(block, indent=2)
        ),
    }
    request = urllib.request.Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            body = json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"OpenAI request failed ({exc.code}): {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"OpenAI request failed: {exc.reason}") from exc
    chunks = []
    for item in body.get("output", []):
        for content in item.get("content", []):
            if isinstance(content.get("text"), str):
                chunks.append(content["text"])
    if not chunks:
        raise RuntimeError("OpenAI response contained no text output")
    return "\n".join(chunks)
