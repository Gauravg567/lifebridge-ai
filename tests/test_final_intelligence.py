"""Regression coverage for media provenance and conditional questions."""
from services.media_bundle import MediaBundle, MediaObservation, media_intelligence


def test_unrelated_media_has_no_questions_or_extra_precautions():
    result = MediaBundle(possible_category="flood", observations=[
        MediaObservation(attachment=1, relevance="unrelated", observation=""),
    ])
    data = media_intelligence(result)
    assert data == {"relevant_attachments": [], "questions": [], "extra_precautions": []}


def test_media_flood_questions_and_conditional_precautions():
    result = MediaBundle(possible_category="flood", observations=[
        MediaObservation(attachment=1, relevance="relevant", observation="Water visible indoors"),
        MediaObservation(attachment=2, relevance="unrelated", observation=""),
    ])
    data = media_intelligence(result)
    assert data["relevant_attachments"] == [1]
    assert len(data["questions"]) == 4
    assert len(data["extra_precautions"]) == 2
    assert all(item["condition"].startswith("If ") for item in data["extra_precautions"])
    assert all(item["sources"][0]["url"].startswith("https://") for item in data["extra_precautions"])


def test_unclear_media_does_not_create_specific_precautions():
    result = MediaBundle(possible_category="flood", observations=[
        MediaObservation(attachment=1, relevance="unclear", observation="Unclear image"),
    ])
    assert not media_intelligence(result)["extra_precautions"]


def test_cross_attachment_field_is_backward_compatible():
    result = MediaBundle(observations=[])
    assert result.relationship_between_attachments == ""
