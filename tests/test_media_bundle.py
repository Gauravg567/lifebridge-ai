"""Unified attachment boundary and route tests (no real Gemini calls)."""
from __future__ import annotations

import io

import pytest

from services.input_validator import InputValidationError
from services.media_bundle import MediaBundle, MediaObservation, validate_attachments

JPEG = b"\xff\xd8\xff" + b"x" * 20 + b"\xff\xd9"
MP3 = b"ID3" + b"x" * 30
OGG = b"OggS" + b"x" * 20 + b"OpusHead" + b"x" * 20


def test_multiple_media_and_mpeg():
    assert validate_attachments([("flood.jpg", JPEG), ("voice.mpeg", MP3)]) == [
        (JPEG, "image/jpeg"), (MP3, "audio/mpeg"),
    ]


def test_whatsapp_mislabelled_ogg():
    assert validate_attachments([("voice.mpeg", OGG)]) == [(OGG, "audio/ogg")]


@pytest.mark.parametrize("files", [
    [], [("x.jpg", JPEG)] * 4,
    [("movie.mpeg", b"\x00\x00\x01\xba" + b"x" * 30)],
    [("x.exe", JPEG)], [("x.jpg", MP3)], [("x.mp3", b"ID3" + b"x" * 1_500_000)],
    [("x.jpg", b"x" * 2_100_000), ("y.jpg", b"x" * 2_100_000)],
])
def test_reject_invalid_bundle(files):
    with pytest.raises(InputValidationError):
        validate_attachments(files)


def test_media_only_endpoint(monkeypatch):
    from app import create_app

    def fake(_config, files, text):
        assert len(files) == 2 and text == ""
        return MediaBundle(
            observations=[MediaObservation(attachment=1, relevance="relevant", observation="Water visible indoors.")],
            possible_category="flood",
        )

    monkeypatch.setattr("app.analyze_media_bundle", fake)
    with create_app().test_client() as client:
        response = client.post("/api/v1/media-bundle", data={"attachments": [
            (io.BytesIO(JPEG), "flood.jpg"), (io.BytesIO(MP3), "voice.mpeg"),
        ]}, headers={"X-Media-Consent": "yes"})
    assert response.status_code == 200
    assert response.json["request_status"] == "media_analysis"
    assert "approved_actions" not in response.json
    assert "reported_facts" not in response.json
    assert "no-store" in response.headers["Cache-Control"]


def test_media_bundle_requires_consent(monkeypatch):
    from app import create_app

    def unexpected(*_args):
        raise AssertionError("No AI call without consent")

    monkeypatch.setattr("app.analyze_media_bundle", unexpected)
    with create_app().test_client() as client:
        response = client.post("/api/v1/media-bundle", data={"attachments": (io.BytesIO(JPEG), "flood.jpg")})
    assert response.status_code == 400


def test_invalid_bundle_never_calls_gemini(monkeypatch):
    from app import create_app

    def unexpected(*_args):
        raise AssertionError("No AI call for invalid attachments")

    monkeypatch.setattr("app.analyze_media_bundle", unexpected)
    with create_app().test_client() as client:
        response = client.post("/api/v1/media-bundle", data={"attachments": (io.BytesIO(MP3), "fake.jpg")}, headers={"X-Media-Consent": "yes"})
    assert response.status_code == 400
