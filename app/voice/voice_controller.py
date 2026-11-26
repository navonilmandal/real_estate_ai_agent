import logging
from typing import Dict, Any, Optional
from app.voice.stt_service import stt_service
from app.voice.tts_service import tts_service
from app.agent.agent import orchestrator

logger = logging.getLogger(__name__)


class VoiceController:
    @staticmethod
    async def process_voice_turn(
        audio_content: bytes,
        session_id: str,
        filename: str = "audio.webm",
        content_type: str = "audio/webm",
        skip_tts: bool = False,
        tts_voice: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Coordinates the complete voice conversation pipeline:
        1. Audio -> Groq Whisper STT -> Transcribed text
        2. Transcribed text -> Existing LangChain Agent (Orchestrator) -> Agent response
        3. Agent response -> OpenRouter HeyGen TTS -> Playable audio

        Guarantees:
        - Reuses the existing session ID.
        - Preserves existing conversation history and tools.
        - If STT fails, no empty message is created for the agent.
        - If TTS fails, the agent's text response is preserved and returned.
        """
        # 1. Speech to Text via Groq
        stt_result = await stt_service.transcribe_audio(
            content=audio_content,
            filename=filename,
            content_type=content_type
        )

        if not stt_result["success"] or not stt_result["text"]:
            return {
                "success": False,
                "step": "stt",
                "session_id": session_id,
                "transcript": "",
                "message": "",
                "audio_base64": "",
                "error": stt_result.get("error", "Could not transcribe audio."),
                "status_code": stt_result.get("status_code", 400)
            }

        transcribed_text = stt_result["text"]

        # 2. Process via existing LangChain Agent Orchestrator
        try:
            agent_result = orchestrator.process_message(
                session_id=session_id,
                user_message=transcribed_text
            )
        except Exception as e:
            logger.exception(f"Error in orchestrator processing voice transcript: {e}")
            return {
                "success": False,
                "step": "agent",
                "session_id": session_id,
                "transcript": transcribed_text,
                "message": "",
                "audio_base64": "",
                "error": "Error processing query through AI Sales Agent.",
                "status_code": 500
            }

        agent_message = agent_result.get("message", "")
        lead_id = agent_result.get("lead_id")
        actions = agent_result.get("actions", [])

        # 3. Text to Speech via OpenRouter HeyGen
        audio_base64 = ""
        tts_success = False
        tts_error = None

        if not skip_tts and agent_message:
            tts_result = await tts_service.synthesize_speech(agent_message, voice=tts_voice)
            tts_success = tts_result["success"]
            if tts_success:
                audio_base64 = tts_result.get("audio_base64", "")
            else:
                tts_error = tts_result.get("error")
                logger.warning(f"TTS non-blocking notice: {tts_error}")

        return {
            "success": True,
            "session_id": session_id,
            "transcript": transcribed_text,
            "message": agent_message,
            "lead_id": lead_id,
            "actions": actions,
            "audio_base64": audio_base64,
            "tts_success": tts_success,
            "tts_error": tts_error,
            "status_code": 200
        }


voice_controller = VoiceController()
