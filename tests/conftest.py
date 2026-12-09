"""Shared pytest fixtures for LifeBridge AI test suite."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app
from config import AppConfig
from services.analyzer import IncidentAnalyzer
from services.gemini_service import GeminiService
from services.knowledge_service import KnowledgeBase, load_knowledge_base


@pytest.fixture
def app_config() -> AppConfig:
    """Return deterministic test configuration."""
    return AppConfig(
        gemini_max_transient_retries=1,
        rate_limit_max_requests=50,
        rate_limit_window_seconds=60,
    )


@pytest.fixture
def kb(app_config: AppConfig) -> KnowledgeBase:
    """Load curated knowledge base."""
    return load_knowledge_base(app_config)


class FakeGeminiModels:
    """Configurable fake Gemini models interface for repeatable tests."""

    def __init__(self, handler) -> None:
        self._handler = handler
        self.calls: list[dict[str, object]] = []

    def generate_content(self, *, model: str, contents: str, config: object):
        self.calls.append({"model": model, "contents": contents, "config": config})
        return self._handler(model=model, contents=contents, config=config)


class FakeGeminiClient:
    """Fake google-genai Client wrapper."""

    def __init__(self, handler) -> None:
        self.models = FakeGeminiModels(handler)


def make_fake_response(
    payload: dict[str, object] | str,
    finish_reason: str = "STOP",
    block_reason: str | None = None,
) -> SimpleNamespace:
    """Build a mock GenerateContentResponse-like object."""
    text = payload if isinstance(payload, str) else json.dumps(payload)
    prompt_feedback = (
        SimpleNamespace(block_reason=block_reason) if block_reason is not None else None
    )
    return SimpleNamespace(
        text=text,
        candidates=[SimpleNamespace(finish_reason=finish_reason)],
        prompt_feedback=prompt_feedback,
    )


def build_test_app(handler, rate_limit_max: int = 50):
    """Create a Flask test app wired to a fake Gemini response handler."""
    cfg = AppConfig(
        gemini_max_transient_retries=1,
        rate_limit_max_requests=rate_limit_max,
        rate_limit_window_seconds=60,
    )
    knowledge_base = load_knowledge_base(cfg)
    fake_client = FakeGeminiClient(handler)
    gemini_svc = GeminiService(cfg, client_factory=lambda _key, _timeout: fake_client)
    analyzer = IncidentAnalyzer(cfg, knowledge_base, gemini_svc)
    app = create_app(config=cfg, kb=knowledge_base, analyzer=analyzer)
    app.config["TESTING"] = True
    return app, fake_client
