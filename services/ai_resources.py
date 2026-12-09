"""Reusable Gemini resource lifecycle helpers (never cache incident data or keys)."""
from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from copy import deepcopy
from functools import lru_cache
from typing import TypeVar

from pydantic import BaseModel

_Client = TypeVar("_Client")
_logger = logging.getLogger(__name__)


@lru_cache(maxsize=8)
def _schema_template(model: type[BaseModel]) -> dict:
    return model.model_json_schema()


def schema_for(model: type[BaseModel]) -> dict:
    """Return an isolated schema copy without repeating Pydantic schema generation."""
    return deepcopy(_schema_template(model))


@contextmanager
def managed_client(client: _Client) -> Iterator[_Client]:
    """Release per-request SDK resources even when generation or parsing fails."""
    try:
        yield client
    finally:
        close = getattr(client, "close", None)
        if callable(close):
            try:
                close()
            except Exception as exc:  # noqa: BLE001 - preserve original errors during SDK cleanup
                # Cleanup must not mask the original error, or log keys or reports.
                _logger.warning("gemini_client_cleanup_failed type=%s", type(exc).__name__)
