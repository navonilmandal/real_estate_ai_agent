import io
import wave
import os
from typing import Tuple, Optional
from app.config import settings

ALLOWED_AUDIO_EXTENSIONS = {".webm", ".wav", ".mp3", ".ogg", ".m4a", ".mp4"}
ALLOWED_AUDIO_MIMES = {
    "audio/webm",
    "audio/wav",
    "audio/x-wav",
    "audio/wave",
    "audio/mpeg",
    "audio/mp3",
    "audio/ogg",
    "audio/m4a",
    "audio/mp4",
    "video/webm",
    "application/octet-stream",  # Fallback for raw binary uploads with valid extension
}


def validate_audio_file(filename: str, content: bytes, content_type: Optional[str] = None) -> Tuple[bool, Optional[str]]:
    """
    Validates uploaded audio file:
    - Non-empty content
    - File size within configured limit (default 20MB)
    - Valid audio file extension or MIME type
    """
    if not content or len(content) == 0:
        return False, "Audio file is empty. Please record audio before submitting."

    max_bytes = settings.VOICE_MAX_AUDIO_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        return False, f"Audio file size exceeds the allowed limit of {settings.VOICE_MAX_AUDIO_SIZE_MB}MB."

    ext = os.path.splitext(filename)[1].lower() if filename else ""
    mime_base = content_type.split(";")[0].strip().lower() if content_type else ""

    is_valid_ext = ext in ALLOWED_AUDIO_EXTENSIONS
    if mime_base == "application/octet-stream":
        is_valid_mime = is_valid_ext
    else:
        is_valid_mime = mime_base in ALLOWED_AUDIO_MIMES or mime_base.startswith("audio/")

    if not is_valid_ext and not is_valid_mime:
        return False, f"Unsupported audio format '{ext or mime_base}'. Allowed formats: webm, wav, mp3, ogg, m4a."

    return True, None


def pcm_to_wav(pcm_data: bytes, sample_rate: int = 44100, num_channels: int = 1, sample_width: int = 2) -> bytes:
    """
    Converts raw 16-bit mono/stereo PCM audio into a standard RIFF WAV file with headers.
    """
    if not pcm_data:
        return b""

    # If data already has RIFF WAV header, return as-is
    if pcm_data.startswith(b"RIFF") and b"WAVE" in pcm_data[:16]:
        return pcm_data

    wav_buf = io.BytesIO()
    with wave.open(wav_buf, "wb") as wf:
        wf.setnchannels(num_channels)
        wf.setsampwidth(sample_width)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_data)

    return wav_buf.getvalue()
