"""Unit and integration tests for the Northstar AI Voice Ecosystem (STT + TTS)."""

import io
import wave
import struct
import asyncio
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi.testclient import TestClient

from app.main import app
from app.voice.audio_utils import validate_audio_file, pcm_to_wav
from app.voice.stt_service import SpeechToTextService
from app.voice.tts_service import TextToSpeechService, clean_text_for_speech
from app.voice.voice_controller import VoiceController

client = TestClient(app)


# =========================================================================
# Helper Fixtures & Builders
# =========================================================================

def create_dummy_wav_bytes(duration_ms: int = 100, sample_rate: int = 16000) -> bytes:
    """Generate a minimal valid RIFF WAV byte string for test uploads."""
    num_samples = int(sample_rate * (duration_ms / 1000.0))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        raw_samples = struct.pack(f"<{num_samples}h", *([0] * num_samples))
        wf.writeframes(raw_samples)
    return buffer.getvalue()


def create_dummy_pcm_bytes(num_samples: int = 4410) -> bytes:
    """Generate 16-bit mono 44.1kHz PCM samples (0.1 second of silence)."""
    return struct.pack(f"<{num_samples}h", *([0] * num_samples))


# =========================================================================
# 1. Audio Utils Tests
# =========================================================================

def test_validate_audio_file_valid():
    wav_bytes = create_dummy_wav_bytes(100)
    # Valid WAV
    ok, err = validate_audio_file("sample.wav", wav_bytes, "audio/wav")
    assert ok is True
    assert err is None

    # Valid WebM
    ok, err = validate_audio_file("sample.webm", b"G" * 200, "audio/webm")
    assert ok is True

    # Valid MP4 / M4A
    ok, err = validate_audio_file("sample.m4a", b"M" * 200, "audio/mp4")
    assert ok is True


def test_validate_audio_file_empty():
    ok, err = validate_audio_file("sample.wav", b"", "audio/wav")
    assert ok is False
    assert "empty" in err.lower()


def test_validate_audio_file_unsupported_format():
    ok, err = validate_audio_file("sample.exe", b"X" * 500, "application/octet-stream")
    assert ok is False
    assert "unsupported" in err.lower()


def test_pcm_to_wav_conversion():
    pcm_data = create_dummy_pcm_bytes(4410)
    wav_bytes = pcm_to_wav(pcm_data, sample_rate=44100, num_channels=1, sample_width=2)

    assert len(wav_bytes) > len(pcm_data)
    assert wav_bytes.startswith(b"RIFF")
    assert b"WAVE" in wav_bytes[:16]

    # Verify standard wave library can read the resulting WAV
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getframerate() == 44100
        assert wf.getsampwidth() == 2
        assert wf.getnframes() == 4410


# =========================================================================
# 2. Text-to-Speech Cleaning & Service Tests
# =========================================================================

def test_clean_text_for_speech():
    raw_text = (
        "Hello! **Welcome** to Northstar One. Check [floor plan](https://example.com/plan).\n"
        "- 3 BHK starts at 2.95 Cr.\n"
        "Contact Garry 🤖 🏠!"
    )
    cleaned = clean_text_for_speech(raw_text)
    assert "**" not in cleaned
    assert "https://" not in cleaned
    assert "floor plan" in cleaned
    assert "Welcome" in cleaned


def test_tts_empty_text():
    res = asyncio.run(TextToSpeechService.synthesize_speech(""))
    assert res["success"] is False
    assert "empty" in res["error"].lower()


@patch("httpx.AsyncClient.post")
def test_tts_synthesize_success(mock_post):
    mock_pcm = create_dummy_pcm_bytes(2000)
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.content = mock_pcm
    mock_resp.raise_for_status = MagicMock()
    mock_post.return_value = mock_resp

    res = asyncio.run(TextToSpeechService.synthesize_speech("Hello, welcome to Northstar Homes!"))

    assert res["success"] is True
    assert res["audio_bytes"].startswith(b"RIFF")
    assert len(res["audio_base64"]) > 0
    assert res["content_type"] == "audio/wav"


@patch("httpx.AsyncClient.post")
def test_tts_api_error_handling(mock_post):
    mock_resp = MagicMock()
    mock_resp.status_code = 500
    mock_resp.text = "Internal Server Error"
    mock_post.return_value = mock_resp

    res = asyncio.run(TextToSpeechService.synthesize_speech("Test query"))
    assert res["success"] is False
    assert "500" in res["error"]


# =========================================================================
# 3. Speech-to-Text Service Tests
# =========================================================================

@patch("app.config.settings.GROQ_API_KEY", "gsk_mock_valid_key")
@patch("httpx.AsyncClient.post")
def test_stt_transcribe_success(mock_post):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"text": "I want to visit Northstar One tomorrow at 2 PM"}
    mock_post.return_value = mock_resp

    wav_bytes = create_dummy_wav_bytes(200)
    res = asyncio.run(SpeechToTextService.transcribe_audio(wav_bytes, filename="audio.wav", content_type="audio/wav"))

    assert res["success"] is True
    assert res["text"] == "I want to visit Northstar One tomorrow at 2 PM"


def test_stt_empty_audio():
    res = asyncio.run(SpeechToTextService.transcribe_audio(b"", filename="audio.wav"))
    assert res["success"] is False
    assert "empty" in res["error"].lower()


@patch("app.config.settings.GROQ_API_KEY", "")
def test_stt_missing_api_key():
    wav_bytes = create_dummy_wav_bytes(200)
    res = asyncio.run(SpeechToTextService.transcribe_audio(wav_bytes, filename="audio.wav"))
    assert res["success"] is False
    assert "missing" in res["error"].lower() or "not configured" in res["error"].lower()


@patch("app.config.settings.GROQ_API_KEY", "gsk_mock_valid_key")
@patch("httpx.AsyncClient.post")
def test_stt_api_error_handling(mock_post):
    mock_resp = MagicMock()
    mock_resp.status_code = 401
    mock_resp.text = "Invalid API Key"
    mock_post.return_value = mock_resp

    wav_bytes = create_dummy_wav_bytes(200)
    res = asyncio.run(SpeechToTextService.transcribe_audio(wav_bytes, filename="audio.wav"))

    assert res["success"] is False
    assert "401" in res["error"] or "authentication" in res["error"].lower()


@patch("app.config.settings.GROQ_API_KEY", "gsk_mock_valid_key")
@patch("httpx.AsyncClient.post")
def test_stt_silence_hallucination_filtered(mock_post):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "text": " Thank you.",
        "duration": 1.0,
        "segments": [{"start": 0, "end": 29.98, "text": " Thank you.", "no_speech_prob": 0.0}]
    }
    mock_post.return_value = mock_resp

    wav_bytes = create_dummy_wav_bytes(200)
    res = asyncio.run(SpeechToTextService.transcribe_audio(wav_bytes, filename="audio.wav"))

    assert res["success"] is False
    assert "no clear speech" in res["error"].lower()


# =========================================================================
# 4. Voice Controller Integration & Non-Blocking Fallback Tests
# =========================================================================

@patch("app.voice.voice_controller.orchestrator.process_message")
@patch("app.voice.voice_controller.stt_service.transcribe_audio")
@patch("app.voice.voice_controller.tts_service.synthesize_speech")
def test_voice_controller_turn_success(mock_tts, mock_stt, mock_orchestrator):
    mock_stt.return_value = {
        "success": True,
        "text": "What is the price of 3 BHK?",
        "error": None,
        "status_code": 200
    }
    mock_orchestrator.return_value = {
        "message": "We have 3 BHK starting at 2.95 Cr.",
        "actions": [],
        "session_id": "test-voice-sess",
        "lead_id": "NS-L-101"
    }
    mock_tts.return_value = {
        "success": True,
        "audio_bytes": create_dummy_wav_bytes(100),
        "audio_base64": "UklGRgAAAABXQVZF",
        "content_type": "audio/wav",
        "error": None,
        "status_code": 200
    }

    controller = VoiceController()
    result = asyncio.run(controller.process_voice_turn(
        audio_content=create_dummy_wav_bytes(200),
        session_id="test-voice-sess",
        filename="speech.wav"
    ))

    assert result["success"] is True
    assert result["transcript"] == "What is the price of 3 BHK?"
    assert result["message"] == "We have 3 BHK starting at 2.95 Cr."
    assert result["lead_id"] == "NS-L-101"
    assert result["audio_base64"] == "UklGRgAAAABXQVZF"
    assert result["tts_success"] is True


@patch("app.voice.voice_controller.orchestrator.process_message")
@patch("app.voice.voice_controller.stt_service.transcribe_audio")
@patch("app.voice.voice_controller.tts_service.synthesize_speech")
def test_voice_controller_non_blocking_tts_fallback(mock_tts, mock_stt, mock_orchestrator):
    """If TTS fails or is unavailable, the agent text response must still succeed!"""
    mock_stt.return_value = {
        "success": True,
        "text": "Book visit tomorrow at 4 PM",
        "error": None,
        "status_code": 200
    }
    mock_orchestrator.return_value = {
        "message": "Site visit booked successfully for 4 PM.",
        "actions": [],
        "session_id": "test-voice-sess",
        "lead_id": "NS-L-102"
    }
    # TTS fails (e.g. provider downtime)
    mock_tts.return_value = {
        "success": False,
        "audio_bytes": b"",
        "audio_base64": "",
        "content_type": "",
        "error": "OpenRouter TTS temporarily unavailable",
        "status_code": 503
    }

    controller = VoiceController()
    result = asyncio.run(controller.process_voice_turn(
        audio_content=create_dummy_wav_bytes(200),
        session_id="test-voice-sess"
    ))

    # Core response must be preserved
    assert result["success"] is True
    assert result["transcript"] == "Book visit tomorrow at 4 PM"
    assert result["message"] == "Site visit booked successfully for 4 PM."
    assert result["lead_id"] == "NS-L-102"
    assert result["audio_base64"] == ""
    assert result["tts_success"] is False
    assert "OpenRouter" in result["tts_error"]


# =========================================================================
# 5. FastAPI Endpoints Tests
# =========================================================================

def test_endpoint_synthesize():
    with patch("app.api.voice.tts_service.synthesize_speech") as mock_synth:
        mock_synth.return_value = {
            "success": True,
            "audio_bytes": create_dummy_wav_bytes(100),
            "audio_base64": "UklGRgAAAABXQVZF",
            "content_type": "audio/wav",
            "error": None,
            "status_code": 200
        }
        res = client.post("/api/voice/synthesize", json={"text": "Hello Northstar Homes"})
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["audio_base64"] == "UklGRgAAAABXQVZF"


def test_endpoint_conversation_invalid_audio():
    # Sending empty file
    res = client.post(
        "/api/voice/conversation",
        data={"session_id": "test-session"},
        files={"file": ("empty.wav", b"", "audio/wav")}
    )
    assert res.status_code == 400


@patch("app.api.voice.voice_controller.process_voice_turn")
def test_endpoint_conversation_success(mock_turn):
    mock_turn.return_value = {
        "success": True,
        "session_id": "test-endpoint-sess",
        "transcript": "Namaste, tell me about Sector 79",
        "message": "Northstar One is strategically located in Sector 79 Gurugram.",
        "actions": [],
        "lead_id": "NS-L-999",
        "audio_base64": "UklGRgAAAABXQVZF",
        "tts_success": True,
        "tts_error": None
    }

    wav_bytes = create_dummy_wav_bytes(200)
    res = client.post(
        "/api/voice/conversation",
        data={"session_id": "test-endpoint-sess"},
        files={"file": ("voice.wav", wav_bytes, "audio/wav")}
    )

    assert res.status_code == 200
    data = res.json()
    assert data["session_id"] == "test-endpoint-sess"
    assert data["transcript"] == "Namaste, tell me about Sector 79"
    assert "Northstar One" in data["message"]
    assert data["audio_base64"] == "UklGRgAAAABXQVZF"
    assert data["tts_success"] is True
