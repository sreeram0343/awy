from datetime import datetime, timezone
from typing import Optional, Literal, Dict, Any, List
from pydantic import BaseModel, Field


class VoiceSessionCreate(BaseModel):
    language: Literal["en", "ml"] = Field("en", description="Primary conversation language (English or Malayalam)")
    dealership_id: Optional[str] = Field("apex-kerala-01", description="Identifier of the dealership")
    customer_name: Optional[str] = Field(None, description="Optional customer display name")


class VoiceSessionResponse(BaseModel):
    session_id: str
    language: str
    sample_rate: int = 16000
    websocket_url: str
    status: str = "initialized"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class VoiceTextRequest(BaseModel):
    model_config = {"str_strip_whitespace": True}
    session_id: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=2000)
    synthesize_audio: bool = Field(True, strict=True)
    language: Literal["en", "ml"] = "en"
    customer_id: Optional[str] = None
    consent_given: bool = Field(False, strict=True)


class VoiceTranscribeRequest(BaseModel):
    audio_base64: str = Field(min_length=8, max_length=7_000_000)
    mime_type: str = Field(default="audio/webm", max_length=128)
    language: Literal["en", "ml"] = "en"


class ToolExecutionTrace(BaseModel):
    tool_name: str
    status: str = "success"
    input_parameters: Dict[str, Any] = Field(default_factory=dict)
    output_summary: str
    latency_ms: float = 24.5


class VoiceTextResponse(BaseModel):
    session_id: str
    user_text: str
    response_text: str
    audio_base64: Optional[str] = None
    audio_mime_type: Optional[str] = None
    audio_provider: str = "unconfigured"
    audio_content_type: str = "audio/mpeg"
    provider_status: Optional[str] = None
    error_detail: Optional[str] = None
    language: str
    recommended_vehicles: Optional[List[Dict[str, Any]]] = None
    state: str = "idle"
    tool_executed: Optional[ToolExecutionTrace] = None
    session_memory: Optional[Dict[str, Any]] = None


class FeedbackCreate(BaseModel):
    session_id: Optional[str] = None
    query: str
    response_text: str
    rating: Literal["positive", "negative"]
    category: Optional[str] = "accuracy"
    notes: Optional[str] = None
    language: str = "en"


class ElevenLabsTTSRequest(BaseModel):
    text: str = Field(..., description="Text string to synthesize into speech")
    voice_id: Optional[str] = Field(None, description="Optional custom ElevenLabs Voice ID")
    model_id: Optional[str] = Field(None, description="Optional custom ElevenLabs Model ID")


class ElevenLabsTTSResponse(BaseModel):
    audio_base64: Optional[str] = None
    content_type: str = "audio/mpeg"
    provider: str = "elevenlabs"
    provider_status: str = "ok"
    latency_ms: float = 0.0
    message: Optional[str] = None
    error_detail: Optional[str] = None


class ElevenLabsSessionResponse(BaseModel):
    status: str
    has_api_key: bool
    voice_id: Optional[str] = None
    agent_id: Optional[str] = None
    model_id: str
    signed_url: Optional[str] = None
    conversation_token: Optional[str] = None
    provider_status: Optional[str] = None
    message: Optional[str] = None

