"""Offline checks for the new upload boundary; no API key needed."""
import pytest

from services.input_validator import InputValidationError
from services.media_input import (
    MAX_AUDIO_BYTES,
    MAX_MEDIA_BYTES,
    normalize_media_type,
    validate_media,
)


@pytest.mark.parametrize(("mime", "data"), [
    ("image/jpeg", b"\xff\xd8\xff" + b"x" * 20 + b"\xff\xd9"),
    ("image/png", b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + b"x" * 20),
    ("image/webp", b"RIFFxxxxWEBP" + b"x" * 20),
    ("audio/wav", b"RIFFxxxxWAVE" + b"x" * 20),
    ("audio/mpeg", b"ID3" + b"x" * 20),
    ("audio/ogg", b"OggS" + b"x" * 20 + b"OpusHead"),
])
def test_recognized_signatures(mime, data):
    assert validate_media(data, mime) == mime


@pytest.mark.parametrize("mime", ["text/html", "image/svg+xml", "video/mp4", None])
def test_unsupported_type(mime):
    with pytest.raises(InputValidationError) as exc:
        normalize_media_type(mime)
    assert exc.value.status_code == 415


@pytest.mark.parametrize("data", [b"", b"not a photo" * 10, b"RIFFxxxxWAVE" + b"x" * 20])
def test_invalid_image(data):
    with pytest.raises(InputValidationError) as exc:
        validate_media(data, "image/jpeg")
    assert exc.value.status_code == 400


@pytest.mark.parametrize(("mime", "size"), [("image/png", MAX_MEDIA_BYTES), ("audio/ogg", MAX_AUDIO_BYTES)])
def test_size_cap(mime, size):
    with pytest.raises(InputValidationError) as exc:
        validate_media(b"x" * (size + 1), mime)
    assert exc.value.status_code == 413


def test_ogg_alias():
    assert normalize_media_type("audio/opus") == "audio/ogg"
