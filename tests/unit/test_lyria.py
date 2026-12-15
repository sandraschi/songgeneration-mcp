"""Lyria model choice and Gemini API request shape (offline, no API calls)."""

from __future__ import annotations

import base64
from pathlib import Path
from types import SimpleNamespace

import pytest

from songgeneration_mcp import server


@pytest.fixture(autouse=True)
def _no_google_env(monkeypatch):
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_CLOUD_PROJECT"):
        monkeypatch.delenv(name, raising=False)


def test_model_choice(monkeypatch):
    assert server._lyria_model({}) == "lyria-3.5"  # no API key: Vertex path
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    assert server._lyria_model({}) == "lyria-4"
    assert server._lyria_model({}, 120) == "lyria-4"
    assert server._lyria_model({}, 20) == "lyria-3-clip-preview"
    assert server._lyria_model({"lyria_model": "lyria-3.5"}, 20) == "lyria-3.5"


def test_api_call_shape(monkeypatch):
    seen: dict = {}

    def create(**kw):
        seen["call"] = kw
        data = base64.b64encode(b"ID3-test").decode()
        return SimpleNamespace(output_audio=SimpleNamespace(data=data, mime_type="audio/mpeg"))

    def client(**kw):
        seen["client"] = kw
        return SimpleNamespace(interactions=SimpleNamespace(create=create))

    monkeypatch.setattr("google.genai.Client", client)
    res = server._run_lyria_api_sync("calm piano", 35, "test-key", "lyria-4")

    assert seen["client"]["http_options"].api_version == "v1beta"
    assert seen["client"]["http_options"].timeout == 300_000
    assert seen["call"]["model"] == "lyria-4"
    assert "about 45 seconds" in seen["call"]["input"]
    assert res["duration"] == 45
    assert Path(str(res["file"])).read_bytes() == b"ID3-test"


def test_no_audio_raises(monkeypatch):
    fake = SimpleNamespace(interactions=SimpleNamespace(create=lambda **_: SimpleNamespace(output_audio=None)))
    monkeypatch.setattr("google.genai.Client", lambda **_: fake)
    with pytest.raises(ValueError, match="no audio"):
        server._run_lyria_api_sync("x", 60, "test-key", "lyria-4")
