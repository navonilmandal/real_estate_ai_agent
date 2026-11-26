from typing import Optional, List, Dict, Any
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, status
from pydantic import BaseModel
from app.voice.stt_service import stt_service
from app.voice.tts_service import tts_service
from app.voice.voice_controller import voice_controller

router = APIRouter(prefix="/api/voice", tags=["Voice Ecosystem"])


class SynthesizeRequest(BaseModel):
    text: str
    voice: Optional[str] = None


class SynthesizeResponse(BaseModel):
    success: bool
    audio_base64: str
    content_type: str = "audio/wav"
    error: Optional[str] = None


class TranscribeResponse(BaseModel):
    success: bool
    text: str
    error: Optional[str] = None


class VoiceConversationResponse(BaseModel):
    success: bool
    session_id: str
    transcript: str
    message: str
    lead_id: Optional[str] = None
    actions: List[Dict[str, Any]] = []
    audio_base64: Optional[str] = None
    tts_success: bool = False
    tts_error: Optional[str] = None
    error: Optional[str] = None


@router.post("/transcribe", response_model=TranscribeResponse)
async def transcribe_endpoint(
    file: Optional[UploadFile] = File(None),
    audio: Optional[UploadFile] = File(None)
):
    """
    Transcribes audio into text using Groq Whisper (whisper-large-v3-turbo).
    Accepts either 'file' or 'audio' form parameter.
    """
    upload = file or audio
    if not upload:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing audio file upload. Provide 'file' or 'audio' field."
        )

    content = await upload.read()
    res = await stt_service.transcribe_audio(
        content=content,
        filename=upload.filename or "audio.webm",
        content_type=upload.content_type or "audio/webm"
    )

    if not res["success"]:
        raise HTTPException(
            status_code=res.get("status_code", 400),
            detail=res.get("error", "Transcription failed.")
        )

    return TranscribeResponse(
        success=True,
        text=res["text"],
        error=None
    )


@router.post("/synthesize", response_model=SynthesizeResponse)
async def synthesize_endpoint(req: SynthesizeRequest):
    """
    Generates speech audio from text using OpenRouter HeyGen Voice Turbo.
    """
    res = await tts_service.synthesize_speech(req.text, voice=req.voice)
    if not res["success"]:
        raise HTTPException(
            status_code=res.get("status_code", 400),
            detail=res.get("error", "Speech generation failed.")
        )

    return SynthesizeResponse(
        success=True,
        audio_base64=res["audio_base64"],
        content_type=res.get("content_type", "audio/wav"),
        error=None
    )


@router.post("/conversation", response_model=VoiceConversationResponse)
async def voice_conversation_endpoint(
    file: Optional[UploadFile] = File(None),
    audio: Optional[UploadFile] = File(None),
    session_id: str = Form(...),
    skip_tts: bool = Form(False),
    voice: Optional[str] = Form(None)
):
    """
    Coordinates the end-to-end voice interaction:
    Transcribes speech -> Invokes AI Sales Agent -> Generates speech response.
    Accepts either 'file' or 'audio' upload field.
    """
    upload = file or audio
    if not upload:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing audio file upload. Provide 'file' or 'audio' field."
        )

    content = await upload.read()
    res = await voice_controller.process_voice_turn(
        audio_content=content,
        session_id=session_id,
        filename=upload.filename or "audio.webm",
        content_type=upload.content_type or "audio/webm",
        skip_tts=skip_tts,
        tts_voice=voice
    )

    if not res["success"]:
        raise HTTPException(
            status_code=res.get("status_code", 400),
            detail=res.get("error", "Voice conversation failed.")
        )

    return VoiceConversationResponse(
        success=True,
        session_id=res["session_id"],
        transcript=res["transcript"],
        message=res["message"],
        lead_id=res.get("lead_id"),
        actions=res.get("actions", []),
        audio_base64=res.get("audio_base64"),
        tts_success=res.get("tts_success", False),
        tts_error=res.get("tts_error"),
        error=None
    )
