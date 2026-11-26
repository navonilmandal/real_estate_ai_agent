import os
import logging
import httpx
from typing import Dict, Any, Optional
from app.config import settings
from app.voice.audio_utils import validate_audio_file

logger = logging.getLogger(__name__)

GROQ_TRANSCRIPTION_URL = "https://api.groq.com/openai/v1/audio/transcriptions"


class SpeechToTextService:
    @staticmethod
    async def transcribe_audio(
        content: bytes,
        filename: str = "audio.webm",
        content_type: str = "audio/webm"
    ) -> Dict[str, Any]:
        """
        Transcribes audio using Groq Whisper API (whisper-large-v3-turbo).
        Supports English, Hindi, and Hinglish.

        Returns:
            {"success": bool, "text": str, "error": Optional[str], "status_code": int}
        """
        if not settings.VOICE_ENABLED:
            return {
                "success": False,
                "text": "",
                "error": "Voice ecosystem is currently disabled in configuration (VOICE_ENABLED=false).",
                "status_code": 403
            }

        # 1. Validate audio
        is_valid, err_msg = validate_audio_file(filename, content, content_type)
        if not is_valid:
            return {
                "success": False,
                "text": "",
                "error": err_msg,
                "status_code": 400
            }

        # 2. Validate Groq API Key
        groq_key = settings.GROQ_API_KEY.strip() if settings.GROQ_API_KEY else ""
        if not groq_key or groq_key.startswith("your_"):
            return {
                "success": False,
                "text": "",
                "error": "Groq API key is missing or not configured. Please set GROQ_API_KEY in .env.",
                "status_code": 503
            }

        # Determine extension and sanitized filename & MIME type
        ext = os.path.splitext(filename)[1].lower() if filename else ".webm"
        if not ext:
            ext = ".webm"
        safe_filename = f"speech_input{ext}"
        clean_mime = (content_type or "audio/webm").split(";")[0].strip() or "audio/webm"

        # 3. Call Groq STT API
        headers = {
            "Authorization": f"Bearer {groq_key}"
        }
        files = {
            "file": (safe_filename, content, clean_mime)
        }
        data = {
            "model": settings.GROQ_STT_MODEL or "whisper-large-v3-turbo",
            "response_format": "verbose_json",
            "temperature": "0.0",
            "prompt": "Northstar Homes, Northstar One, Sector 79 Gurugram, 2 BHK, 3 BHK, 4 BHK, crore, lakh, budget, price, site visit, booking, kharidna hai, chahiye."
        }

        try:
            async with httpx.AsyncClient(timeout=float(settings.VOICE_REQUEST_TIMEOUT)) as client:
                response = await client.post(
                    GROQ_TRANSCRIPTION_URL,
                    headers=headers,
                    files=files,
                    data=data
                )

            if response.status_code == 200:
                result_json = response.json()
                transcribed_text = result_json.get("text", "").strip()

                segments = result_json.get("segments") or []
                if segments and len(segments) == 1:
                    seg = segments[0]
                    no_speech = seg.get("no_speech_prob", 0)
                    hallucinations = {"thank you.", "thank you", "thanks.", "bye.", "you", "..."}
                    if transcribed_text.lower() in hallucinations and (
                        no_speech > 0.6 or (result_json.get("duration", 0) <= 1.5 and seg.get("end", 0) >= 20)
                    ):
                        logger.warning(f"Filtered Whisper silence hallucination '{transcribed_text}' (bytes={len(content)})")
                        return {
                            "success": False,
                            "text": "",
                            "error": "No clear speech was detected in the recorded audio. Please check your microphone and try speaking again.",
                            "status_code": 200
                        }

                if not transcribed_text:
                    return {
                        "success": False,
                        "text": "",
                        "error": "No speech was detected in the recorded audio. Please try speaking more clearly.",
                        "status_code": 200
                    }

                logger.info(f"Successfully transcribed audio ({len(content)} bytes) -> '{transcribed_text[:60]}...'")
                return {
                    "success": True,
                    "text": transcribed_text,
                    "error": None,
                    "status_code": 200
                }

            elif response.status_code == 401:
                logger.error("Groq STT failed: Invalid API key (401 Unauthorized)")
                return {
                    "success": False,
                    "text": "",
                    "error": "Groq authentication failed. The provided GROQ_API_KEY is invalid.",
                    "status_code": 401
                }

            elif response.status_code == 429:
                logger.warning("Groq STT rate limit reached (429 Too Many Requests)")
                return {
                    "success": False,
                    "text": "",
                    "error": "Speech transcription rate limit reached. Please wait a moment and try again.",
                    "status_code": 429
                }

            else:
                err_body = response.text[:200]
                logger.error(f"Groq STT error {response.status_code} (file={safe_filename}, mime={clean_mime}, bytes={len(content)}): {err_body}")
                return {
                    "success": False,
                    "text": "",
                    "error": f"Speech transcription service error (Code {response.status_code}). Please try again.",
                    "status_code": response.status_code
                }

        except httpx.TimeoutException:
            logger.error("Groq STT request timed out.")
            return {
                "success": False,
                "text": "",
                "error": "Speech transcription timed out. Please try a shorter audio recording.",
                "status_code": 504
            }
        except Exception as e:
            logger.exception(f"Unexpected error calling Groq STT: {e}")
            return {
                "success": False,
                "text": "",
                "error": "Network or service failure during speech transcription.",
                "status_code": 500
            }


stt_service = SpeechToTextService()
