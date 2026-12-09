"""Offline tests for retry and optional fallback model selection."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from config import AppConfig
from services import media_bundle
from services.gemini_service import GeminiServiceError


class FakeAPIError(Exception):
    def __init__(self, code):
        self.code = code


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(media_bundle.genai_errors, "APIError", FakeAPIError)
    sleep = Mock()
    monkeypatch.setattr(media_bundle.time, "sleep", sleep)
    generate = Mock()
    return SimpleNamespace(models=SimpleNamespace(generate_content=generate)), generate, sleep


def test_media_retries_transient_once(api):
    client, generate, sleep = api
    generate.side_effect = [FakeAPIError(503), "ok"]
    assert media_bundle._generate_media_response(AppConfig(), client, [], None) == "ok"
    assert generate.call_count == 2
    sleep.assert_called_once_with(0.75)


def test_media_fallback_optional(api):
    client, generate, _ = api
    generate.side_effect = [FakeAPIError(503), "ok"]
    cfg = AppConfig(gemini_media_fallback_model="test-fallback")
    assert media_bundle._generate_media_response(cfg, client, [], None) == "ok"
    assert [call.kwargs["model"] for call in generate.call_args_list] == [cfg.gemini_model, "test-fallback"]


@pytest.mark.parametrize("code", [400, 401, 403, 404, 429])
def test_media_does_not_retry_nontransient(api, code):
    client, generate, sleep = api
    generate.side_effect = FakeAPIError(code)
    with pytest.raises(GeminiServiceError):
        media_bundle._generate_media_response(AppConfig(), client, [], None)
    assert generate.call_count == 1
    sleep.assert_not_called()


def test_media_retry_cap(api):
    client, generate, sleep = api
    generate.side_effect = FakeAPIError(503)
    with pytest.raises(GeminiServiceError) as exc:
        media_bundle._generate_media_response(AppConfig(gemini_max_transient_retries=2), client, [], None)
    assert exc.value.code == "GEMINI_UPSTREAM_UNAVAILABLE"
    assert generate.call_count == 2
    sleep.assert_called_once()


def test_media_retry_can_be_disabled(api):
    client, generate, sleep = api
    generate.side_effect = FakeAPIError(503)
    with pytest.raises(GeminiServiceError):
        media_bundle._generate_media_response(AppConfig(gemini_max_transient_retries=0), client, [], None)
    assert generate.call_count == 1
    sleep.assert_not_called()
