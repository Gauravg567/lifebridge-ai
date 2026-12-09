"""Bounded binary upload checks; signatures are not full decoder or authenticity checks."""
from __future__ import annotations

from services.input_validator import InputValidationError

MAX_MEDIA_BYTES = 3_000_000
MAX_AUDIO_BYTES = 1_500_000
MIME_ALIASES = {"audio/mp3": "audio/mpeg", "audio/x-wav": "audio/wav",
                "application/ogg": "audio/ogg", "audio/opus": "audio/ogg"}
ALLOWED = {"image/jpeg", "image/png", "image/webp", "audio/wav", "audio/mpeg", "audio/ogg"}


def normalize_media_type(content_type: str | None) -> str:
    mime = (content_type or "").split(";", 1)[0].strip().lower()
    mime = MIME_ALIASES.get(mime, mime)
    if mime not in ALLOWED:
        raise InputValidationError("UNSUPPORTED_MEDIA_TYPE", "Choose JPG, PNG, WebP, WAV, MP3 or OGG/Opus audio.", 415)
    return mime


def validate_media(data: bytes, content_type: str | None) -> str:
    mime = normalize_media_type(content_type)
    limit = MAX_AUDIO_BYTES if mime.startswith("audio/") else MAX_MEDIA_BYTES
    if len(data) > limit:
        raise InputValidationError("PAYLOAD_TOO_LARGE", "Media exceeds the upload size limit.", 413)
    if len(data) < 16:
        raise InputValidationError("INVALID_MEDIA", "The file is empty or too short.", 400)
    valid = False
    if mime == "image/jpeg":
        valid = data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9")
    elif mime == "image/png":
        valid = data.startswith(b"\x89PNG\r\n\x1a\n") and data[12:16] == b"IHDR"
    elif mime == "image/webp":
        valid = data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    elif mime == "audio/wav":
        valid = data[:4] == b"RIFF" and data[8:12] == b"WAVE"
    elif mime == "audio/mpeg":
        valid = data.startswith(b"ID3") or (data[0] == 255 and data[1] & 224 == 224)
    elif mime == "audio/ogg":
        valid = data.startswith(b"OggS") and (b"OpusHead" in data[:512] or b"\x01vorbis" in data[:512])
    if not valid:
        raise InputValidationError("INVALID_MEDIA", "File contents do not match the selected media format.", 400)
    return mime
