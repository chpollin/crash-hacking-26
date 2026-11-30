"""The .env loader and the chat client: parsing, retry, and that no secret leaves the module."""

from __future__ import annotations

import email.message
import io
import json
import urllib.error

import pytest

from pipeline.dhinfra import Client, DhinfraError, load_env

SECRET_KEY = "sk-test-0123456789-secret"
SECRET_URL = "https://cluster.invalid/secret-path/v1"


def test_load_env_parses_and_does_not_override(tmp_path):
    env = tmp_path / ".env"
    env.write_text(
        '# comment\n\nDHINFRA_API_KEY=abc=def\nexport DHINFRA_BASE_URL="https://x.invalid/v1"\n'
        "DHINFRA_MODEL='m1'\nNOEQUALS\n",
        encoding="utf-8",
    )
    environ = {"DHINFRA_MODEL": "kept"}
    names = load_env(env, environ)
    assert environ == {
        "DHINFRA_API_KEY": "abc=def",
        "DHINFRA_BASE_URL": "https://x.invalid/v1",
        "DHINFRA_MODEL": "kept",
    }
    assert names == ["DHINFRA_API_KEY", "DHINFRA_BASE_URL"]
    assert load_env(tmp_path / "missing", environ) == []


def _http_error(code: int, retry_after: str | None = None) -> urllib.error.HTTPError:
    headers = email.message.Message()
    if retry_after:
        headers["Retry-After"] = retry_after
    return urllib.error.HTTPError(
        f"{SECRET_URL}/chat/completions?key={SECRET_KEY}", code, "err", headers, io.BytesIO(b"")
    )


def _client(answers, sleeps):
    def opener(request, timeout):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return io.BytesIO(json.dumps(answer).encode("utf-8"))

    return Client(base_url=SECRET_URL, api_key=SECRET_KEY, opener=opener, sleep=sleeps.append, pause=0)


def test_no_secret_in_error_or_repr():
    for error in (_http_error(401), urllib.error.URLError(f"cannot reach {SECRET_URL} with {SECRET_KEY}")):
        client = _client([error] * 6, [])
        with pytest.raises(DhinfraError) as caught:
            client.chat("m", [{"role": "user", "content": "x"}], 10)
        text = f"{caught.value} {caught.value!r} {client!r}"
        assert SECRET_KEY not in text and SECRET_URL not in text and "cluster.invalid" not in text
        assert caught.value.__cause__ is None and caught.value.__suppress_context__
    assert caught.value.kind == "URLError"


def test_missing_credentials_message_names_no_value():
    with pytest.raises(DhinfraError) as caught:
        Client.from_env({"DHINFRA_BASE_URL": SECRET_URL})
    assert SECRET_URL not in str(caught.value)


def test_retry_after_and_body():
    sent = []
    sleeps = []
    answer = {"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}],
              "usage": {"prompt_tokens": 7, "completion_tokens": 3, "completion_tokens_details": {"reasoning_tokens": 1}}}  # fmt: skip
    answers = [_http_error(429, "3"), answer]

    def opener(request, timeout):
        sent.append(json.loads(request.data))
        item = answers.pop(0)
        if isinstance(item, Exception):
            raise item
        return io.BytesIO(json.dumps(item).encode("utf-8"))

    client = Client(base_url=SECRET_URL, api_key=SECRET_KEY, opener=opener, sleep=sleeps.append, pause=0)
    result = client.chat("m", [{"role": "user", "content": "x"}], 50)
    assert 3.0 in sleeps
    assert (result.prompt_tokens, result.completion_tokens, result.reasoning_tokens, result.retries) == (7, 3, 1, 1)
    body = sent[-1]
    assert body["temperature"] == 0 and body["seed"] == 0 and body["max_tokens"] == 50
    assert body["chat_template_kwargs"] == {"thinking": False}
    assert client.requests == 2


def test_client_error_is_not_retried():
    client = _client([_http_error(400), _http_error(400)], [])
    with pytest.raises(DhinfraError) as caught:
        client.chat("m", [], 10)
    assert caught.value.status == 400 and client.requests == 1
