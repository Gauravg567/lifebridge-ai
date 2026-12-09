"""Media endpoint regression checks; Gemini is mocked."""
from app import create_app
from services.media_service import MediaDraft

JPEG = b"\xff\xd8\xff" + b"x" * 20 + b"\xff\xd9"


def test_media_needs_consent(monkeypatch):
    def unexpected(*args):
        raise AssertionError("Gemini must not be called")
    monkeypatch.setattr("app.extract_media_draft", unexpected)
    with create_app().test_client() as client:
        response = client.post("/api/v1/media-draft", data=JPEG, content_type="image/jpeg")
    assert response.status_code == 400


def test_media_draft_no_actions(monkeypatch):
    monkeypatch.setattr("app.extract_media_draft", lambda *args: MediaDraft(relevance="relevant", draft="Water visible indoors."))
    with create_app().test_client() as client:
        response = client.post("/api/v1/media-draft", data=JPEG, content_type="image/jpeg", headers={"X-Media-Consent": "yes"})
    assert response.status_code == 200
    assert response.json["requires_user_review"] is True
    assert "approved_actions" not in response.json
    assert "no-store" in response.headers["Cache-Control"]


def test_invalid_media_skips_gemini(monkeypatch):
    def unexpected(*args):
        raise AssertionError("Gemini must not be called")
    monkeypatch.setattr("app.extract_media_draft", unexpected)
    with create_app().test_client() as client:
        response = client.post("/api/v1/media-draft", data=b"not an image" * 10, content_type="image/jpeg", headers={"X-Media-Consent": "yes"})
    assert response.status_code == 400
