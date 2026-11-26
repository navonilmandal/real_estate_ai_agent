import re
import logging
import base64
import httpx
from typing import Dict, Any, Optional
from app.config import settings
from app.voice.audio_utils import pcm_to_wav

logger = logging.getLogger(__name__)

OPENROUTER_SPEECH_URL = "https://openrouter.ai/api/v1/audio/speech"


def clean_text_for_speech(text: str) -> str:
    """
    Cleans markdown formatting, links, emojis, and symbols from text
    to optimize natural speech synthesis.
    """
    if not text:
        return ""
    # Remove markdown bold/italics
    cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    cleaned = re.sub(r"\*([^*]+)\*", r"\1", cleaned)
    cleaned = re.sub(r"__([^_]+)__", r"\1", cleaned)
    cleaned = re.sub(r"_([^_]+)_", r"\1", cleaned)
    # Remove markdown links [title](url) -> title
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    # Remove raw URLs
    cleaned = re.sub(r"https?://\S+", "", cleaned)
    # Remove bullet points / list numbers
    cleaned = re.sub(r"^\s*[-*•]\s+", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"^\s*\d+\.\s+", "", cleaned, flags=re.MULTILINE)
    # Remove excessive special characters but keep punctuation
    cleaned = re.sub(r"[#`~|]", "", cleaned)
    # Collapse multiple whitespaces/newlines
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


class TextToSpeechService:
    @staticmethod
    async def synthesize_speech(
        text: str,
        voice: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Synthesizes speech using OpenRouter HeyGen Voice Turbo API (heygen/heygen-voice-1-turbo:free).
        Converts the returned PCM audio stream into a standard playable WAV file.

        Returns:
            {
                "success": bool,
                "audio_bytes": bytes,
                "audio_base64": str,
                "content_type": str,
                "error": Optional[str],
                "status_code": int
            }
        """
        if not settings.VOICE_ENABLED:
            return {
                "success": False,
                "audio_bytes": b"",
                "audio_base64": "",
                "content_type": "audio/wav",
                "error": "Voice ecosystem is currently disabled in configuration (VOICE_ENABLED=false).",
                "status_code": 403
            }

        cleaned_text = clean_text_for_speech(text)
        if not cleaned_text:
            return {
                "success": False,
                "audio_bytes": b"",
                "audio_base64": "",
                "content_type": "audio/wav",
                "error": "Text for speech synthesis is empty.",
                "status_code": 400
            }

        openrouter_key = settings.OPENROUTER_API_KEY.strip() if settings.OPENROUTER_API_KEY else ""
        if not openrouter_key or openrouter_key.startswith("your_"):
            return {
                "success": False,
                "audio_bytes": b"",
                "audio_base64": "",
                "content_type": "audio/wav",
                "error": "OpenRouter API key is missing or not configured. Please set OPENROUTER_API_KEY in .env.",
                "status_code": 503
            }

        # Select voice (default: gareth from verified HeyGen voices)
        selected_voice = voice or settings.OPENROUTER_TTS_VOICE or "gareth"

        headers = {
            "Authorization": f"Bearer {openrouter_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": settings.OPENROUTER_TTS_MODEL or "heygen/heygen-voice-1-turbo:free",
            "input": cleaned_text[:1000],  # Limit to reasonable speech segment
            "voice": selected_voice,
            "response_format": "pcm"
        }

        try:
            async with httpx.AsyncClient(timeout=float(settings.VOICE_REQUEST_TIMEOUT)) as client:
                response = await client.post(
                    OPENROUTER_SPEECH_URL,
                    headers=headers,
                    json=payload
                )

            if response.status_code == 200:
                raw_audio = response.content
                content_type = response.headers.get("Content-Type", "")

                # If returned PCM, wrap in standard WAV header for browser audio element playback
                if "pcm" in content_type.lower() or not raw_audio.startswith(b"RIFF"):
                    wav_audio = pcm_to_wav(raw_audio, sample_rate=44100, num_channels=1, sample_width=2)
                else:
                    wav_audio = raw_audio

                audio_b64 = base64.b64encode(wav_audio).decode("utf-8")
                logger.info(f"Synthesized speech with HeyGen ({len(wav_audio)} WAV bytes) for voice '{selected_voice}'.")

                return {
                    "success": True,
                    "audio_bytes": wav_audio,
                    "audio_base64": audio_b64,
                    "content_type": "audio/wav",
                    "error": None,
                    "status_code": 200
                }

            elif response.status_code == 401:
                logger.error("OpenRouter TTS failed: Invalid API key (401 Unauthorized)")
                return {
                    "success": False,
                    "audio_bytes": b"",
                    "audio_base64": "",
                    "content_type": "audio/wav",
                    "error": "OpenRouter authentication failed for speech generation.",
                    "status_code": 401
                }

            elif response.status_code == 429:
                logger.warning("OpenRouter TTS rate limit reached (429)")
                return {
                    "success": False,
                    "audio_bytes": b"",
                    "audio_base64": "",
                    "content_type": "audio/wav",
                    "error": "HeyGen speech generation rate limit reached. Retaining text response.",
                    "status_code": 429
                }

            else:
                err_text = response.text[:200]
                logger.warning(f"OpenRouter HeyGen TTS returned code {response.status_code}: {err_text}")
                return {
                    "success": False,
                    "audio_bytes": b"",
                    "audio_base64": "",
                    "content_type": "audio/wav",
                    "error": f"Speech generation model error (Code {response.status_code}): {err_text}",
                    "status_code": response.status_code
                }

        except httpx.TimeoutException:
            logger.error("OpenRouter TTS request timed out.")
            return {
                "success": False,
                "audio_bytes": b"",
                "audio_base64": "",
                "content_type": "audio/wav",
                "error": "Speech generation timed out. Retaining text response.",
                "status_code": 504
            }
        except Exception as e:
            logger.exception(f"Unexpected error in OpenRouter HeyGen TTS: {e}")
            return {
                "success": False,
                "audio_bytes": b"",
                "audio_base64": "",
                "content_type": "audio/wav",
                "error": "Unexpected service failure during speech generation.",
                "status_code": 500
            }


tts_service = TextToSpeechService()
