"""Minimal client for the OpenAI-compatible chat API of the DHinfra.at cluster.

The key and the base URL come from `DHINFRA_API_KEY` and `DHINFRA_BASE_URL`,
which the human operator sets in the process environment or in the gitignored
`.env` of the repository root (`load_env`). Neither value is ever printed,
logged, written to a file or put into an exception message: errors carry only
the exception class and the HTTP status (CLAUDE.md, Rules). The base URL ends
in `/v1` already.

Requests run strictly one after the other, with a pause of at least PAUSE
seconds between them, and honour 429 and Retry-After with backoff, so the
cluster sees at most one request in flight from this process.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from collections.abc import Callable, MutableMapping
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
KEYS = ("DHINFRA_API_KEY", "DHINFRA_BASE_URL", "DHINFRA_MODEL")
PAUSE = 0.5
TIMEOUT = 120
MAX_RETRIES = 4
RETRY_STATUS = frozenset({429, 500, 502, 503, 504})
MAX_BACKOFF = 60.0


def load_env(path: Path = REPO / ".env", environ: MutableMapping[str, str] | None = None) -> list[str]:
    """Set KEY=VALUE lines of a `.env` file that the environment does not set yet.

    Comments, blank lines and an `export ` prefix are ignored, surrounding quotes
    stripped. Returns the names that were set, never the values.
    """
    environ = os.environ if environ is None else environ
    if not path.is_file():
        return []
    set_names = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.removeprefix("export ").partition("=")
        name, value = name.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if name and name not in environ:
            environ[name] = value
            set_names.append(name)
    return set_names


class DhinfraError(Exception):
    """A failed request; carries only the exception class and the HTTP status."""

    def __init__(self, kind: str, status: int | None = None) -> None:
        super().__init__(f"{kind} (status {status})")
        self.kind = kind
        self.status = status


@dataclass
class ChatResult:
    content: str
    prompt_tokens: int | None
    completion_tokens: int | None
    finish_reason: str | None
    seconds: float
    retries: int = 0
    reasoning_tokens: int | None = None


@dataclass
class Client:
    """Sequential chat client; `repr` shows no secret."""

    base_url: str = field(repr=False)
    api_key: str = field(repr=False)
    pause: float = PAUSE
    timeout: float = TIMEOUT
    opener: Callable = field(default=urllib.request.urlopen, repr=False)
    sleep: Callable[[float], None] = field(default=time.sleep, repr=False)
    requests: int = 0
    _last: float = field(default=0.0, repr=False)

    @classmethod
    def from_env(cls, environ: MutableMapping[str, str] | None = None, **kwargs) -> Client:
        environ = os.environ if environ is None else environ
        base, key = environ.get("DHINFRA_BASE_URL"), environ.get("DHINFRA_API_KEY")
        if not base or not key:
            raise DhinfraError("MissingCredentials")
        return cls(base_url=base.rstrip("/"), api_key=key, **kwargs)

    def _request(self, method: str, path: str, body: dict | None) -> tuple[dict, int]:
        """One HTTP exchange with pause, retry and secret-free errors; (json, retries)."""
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        for attempt in range(MAX_RETRIES + 1):
            wait = self.pause - (time.monotonic() - self._last)
            if wait > 0:
                self.sleep(wait)
            request = urllib.request.Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
            status, retry_after = None, None
            try:
                self.requests += 1
                with self.opener(request, timeout=self.timeout) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                self._last = time.monotonic()
                return payload, attempt
            except urllib.error.HTTPError as exc:
                status = exc.code
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                kind = type(exc).__name__
            except (TimeoutError, urllib.error.URLError, ConnectionError) as exc:
                kind = type(exc).__name__
            except ValueError as exc:  # an answer that is not JSON
                self._last = time.monotonic()
                raise DhinfraError(type(exc).__name__) from None
            self._last = time.monotonic()
            retryable = status in RETRY_STATUS or status is None
            if not retryable or attempt == MAX_RETRIES:
                # `from None`: the chained exception can hold the URL; only class and status leave.
                raise DhinfraError(kind, status) from None
            try:
                delay = float(retry_after) if retry_after else 2.0 * 2**attempt
            except ValueError:
                delay = 2.0 * 2**attempt
            self.sleep(min(delay, MAX_BACKOFF))
        raise DhinfraError("RetriesExhausted")  # unreachable; keeps the type checker calm

    def models(self) -> list[str]:
        payload, _ = self._request("GET", "/models", None)
        return sorted(m.get("id", "") for m in payload.get("data", []))

    def chat(
        self,
        model: str,
        messages: list[dict],
        max_tokens: int,
        json_mode: bool = True,
        temperature: float = 0,
        seed: int = 0,
        reasoning_effort: str | None = None,
    ) -> ChatResult:
        """One chat completion with thinking switched off; the raw text is returned unparsed.

        `reasoning_effort` is sent only when given: glm-5.3-flash reasons despite the thinking
        switch, and "low" cut its reasoning tokens by an order of magnitude (probe of 2026-11-30).
        """
        body = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "seed": seed,
            "max_tokens": max_tokens,
            # Thinking off: with thinking on, a trial spent 4,000 output tokens without answering.
            # glm-5.3-flash still reports reasoning tokens with this switch (probe of 2026-11-30),
            # so callers size max_tokens for reasoning plus answer.
            "chat_template_kwargs": {"thinking": False},
        }
        if reasoning_effort is not None:
            body["reasoning_effort"] = reasoning_effort
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        started = time.monotonic()
        payload, retries = self._request("POST", "/chat/completions", body)
        choice = (payload.get("choices") or [{}])[0]
        usage = payload.get("usage") or {}
        return ChatResult(
            content=(choice.get("message") or {}).get("content") or "",
            prompt_tokens=usage.get("prompt_tokens"),
            completion_tokens=usage.get("completion_tokens"),
            finish_reason=choice.get("finish_reason"),
            seconds=round(time.monotonic() - started, 3),
            retries=retries,
            reasoning_tokens=(usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
        )
