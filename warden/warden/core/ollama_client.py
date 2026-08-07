"""
Minimal client for a local Ollama server (https://ollama.com).

Used by:
  - the AI Assist panel (analyze a captured request/response)
  - the AI chat sidebar
  - plugins, via the `ai` client handed to `register(app)` as `app.ai`

Talks to Ollama's HTTP API directly over stdlib urllib — no extra
dependency needed. This only ever talks to localhost; nothing leaves
your machine unless your Ollama setup itself is configured to reach
elsewhere.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Callable, Optional


class OllamaError(RuntimeError):
    pass


def _default_base_url() -> str:
    host = os.environ.get("OLLAMA_HOST", "").strip()
    if not host:
        return "http://localhost:11434"
    if not host.startswith(("http://", "https://")):
        host = f"http://{host}"
    return host


class OllamaClient:
    def __init__(self, base_url: Optional[str] = None):
        self.base_url = (base_url or _default_base_url()).rstrip("/")

    def list_models(self) -> list[str]:
        """Names of models already pulled locally (`ollama pull <name>`)."""
        try:
            with urllib.request.urlopen(f"{self.base_url}/api/tags", timeout=5) as resp:
                data = json.loads(resp.read())
        except (urllib.error.URLError, ConnectionError) as e:
            raise OllamaError(
                f"Could not reach Ollama at {self.base_url}. "
                f"Is it running? (try `ollama serve`) — {e}"
            ) from e
        return [m["name"] for m in data.get("models", [])]

    def chat(
        self,
        model: str,
        messages: list[dict],
        stream_callback: Optional[Callable[[str], None]] = None,
        timeout: float = 120.0,
    ) -> str:
        """Send a chat request (list of {"role", "content"} dicts, same
        shape as OpenAI-style chat messages).

        If `stream_callback` is given, it's called with each incremental
        text chunk as it arrives — use this to update a UI live. Either
        way, the full response text is returned once generation finishes.
        """
        payload = json.dumps(
            {"model": model, "messages": messages, "stream": stream_callback is not None}
        ).encode()

        req = urllib.request.Request(
            f"{self.base_url}/api/chat",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if stream_callback is None:
                    body = json.loads(resp.read())
                    return body.get("message", {}).get("content", "")

                pieces: list[str] = []
                for line in resp:
                    line = line.strip()
                    if not line:
                        continue
                    chunk = json.loads(line)
                    piece = chunk.get("message", {}).get("content", "")
                    if piece:
                        pieces.append(piece)
                        stream_callback(piece)
                    if chunk.get("done"):
                        break
                return "".join(pieces)
        except (urllib.error.URLError, ConnectionError) as e:
            raise OllamaError(
                f"Could not reach Ollama at {self.base_url}. "
                f"Is it running? (try `ollama serve`) — {e}"
            ) from e
        except json.JSONDecodeError as e:
            raise OllamaError(f"Unexpected response from Ollama: {e}") from e
