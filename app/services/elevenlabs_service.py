import asyncio
import re
import time
from typing import Optional, Tuple, Dict, Any, List
import httpx

from app.core.config import settings
from app.core.logging import logger


def split_text_for_tts(text: str, max_chars: int = 320) -> List[str]:
    """
    Split long text into sentence-aligned chunks for low-latency,
    uninterrupted TTS synthesis and sequential audio playback.
    """
    cleaned = re.sub(r"\s+", " ", (text or "")).strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    sentences = re.split(r"(?<=[.!?।])\s+", cleaned)
    chunks: List[str] = []
    current = ""
    for sent in sentences:
        if not sent:
            continue
        if len(current) + len(sent) + (1 if current else 0) <= max_chars:
            current = f"{current} {sent}".strip() if current else sent
        else:
            if current:
                chunks.append(current)
            if len(sent) <= max_chars:
                current = sent
            else:
                # Hard-split overly long single sentences on word boundaries
                words = sent.split(" ")
                part = ""
                for w in words:
                    if len(part) + len(w) + (1 if part else 0) <= max_chars:
                        part = f"{part} {w}".strip() if part else w
                    else:
                        if part:
                            chunks.append(part)
                        part = w
                current = part
    if current:
        chunks.append(current)
    return chunks


class ElevenLabsService:
    """
    Production-grade ElevenLabs Voice Agent & TTS integration service.
    Handles credential verification, signed conversation URLs, low-latency TTS,
    and safe fallback handling.
    """

    def __init__(self):
        self.api_url = settings.ELEVENLABS_API_URL.rstrip("/")
        self.default_voice_id = settings.ELEVENLABS_VOICE_ID
        self.default_model_id = settings.ELEVENLABS_MODEL_ID

    def is_configured(self) -> bool:
        return bool(settings.ELEVENLABS_API_KEY and settings.ELEVENLABS_API_KEY.strip())

    async def synthesize_speech(
        self,
        text: str,
        voice_id: Optional[str] = None,
        model_id: Optional[str] = None
    ) -> Tuple[Optional[bytes], str, float]:
        """
        Synthesizes text to speech using ElevenLabs REST API.
        Returns (audio_bytes, content_type, latency_ms).
        If unconfigured or API error occurs, returns (None, content_type, latency_ms).
        """
        start_time = time.time()
        if not self.is_configured():
            logger.info("ElevenLabs API key not configured. Using native audio synthesizer.")
            return None, "audio/wav", 0.0

        target_voice = voice_id or self.default_voice_id
        target_model = model_id or self.default_model_id
        endpoint = f"{self.api_url}/text-to-speech/{target_voice}"

        headers = {
            "xi-api-key": settings.ELEVENLABS_API_KEY,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg"
        }

        payload = {
            "text": text,
            "model_id": target_model,
            "voice_settings": {
                "stability": 0.5,
                "similarity_boost": 0.75,
                "style": 0.0,
                "use_speaker_boost": True
            }
        }

        max_attempts = 2
        for attempt in range(1, max_attempts + 1):
            try:
                async with httpx.AsyncClient(timeout=20.0) as client:
                    response = await client.post(endpoint, json=payload, headers=headers)
                    latency = round((time.time() - start_time) * 1000, 2)

                    if response.status_code == 200:
                        logger.info(f"ElevenLabs TTS succeeded ({len(response.content)} bytes, {latency}ms)")
                        return response.content, "audio/mpeg", latency
                    if response.status_code in {429, 500, 502, 503, 504} and attempt < max_attempts:
                        logger.warning(
                            f"ElevenLabs TTS transient HTTP {response.status_code}, retrying..."
                        )
                        await asyncio.sleep(0.35 * attempt)
                        continue
                    logger.warning(
                        f"ElevenLabs TTS returned HTTP {response.status_code}: {response.text[:200]}"
                    )
                    return None, "audio/mpeg", latency
            except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError) as e:
                latency = round((time.time() - start_time) * 1000, 2)
                if attempt < max_attempts:
                    logger.warning(f"ElevenLabs TTS network error ({type(e).__name__}), retrying...")
                    await asyncio.sleep(0.35 * attempt)
                    continue
                logger.error(f"ElevenLabs TTS connection error: {e}")
                return None, "audio/mpeg", latency
            except Exception as e:
                latency = round((time.time() - start_time) * 1000, 2)
                logger.error(f"ElevenLabs TTS unexpected error: {e}")
                return None, "audio/mpeg", latency
        return None, "audio/mpeg", round((time.time() - start_time) * 1000, 2)

    async def get_signed_conversation_url(
        self, agent_id: Optional[str] = None
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Brokers an ephemeral signed URL for the ElevenLabs Conversational AI Agent.
        Keeps private API keys safely on the backend server.
        """
        if not self.is_configured():
            return None, "ELEVENLABS_API_KEY is not configured in backend environment."

        target_agent = agent_id or settings.ELEVENLABS_AGENT_ID
        if not target_agent:
            return None, "ELEVENLABS_AGENT_ID is not configured."

        endpoint = f"{self.api_url}/convai/conversation/get_signed_url"
        headers = {
            "xi-api-key": settings.ELEVENLABS_API_KEY
        }
        params = {
            "agent_id": target_agent
        }

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                res = await client.get(endpoint, headers=headers, params=params)
                if res.status_code == 200:
                    data = res.json()
                    signed_url = data.get("signed_url")
                    return signed_url, None
                else:
                    return None, f"ElevenLabs API returned HTTP {res.status_code}: {res.text[:200]}"
        except Exception as e:
            logger.error(f"Failed to fetch ElevenLabs signed URL: {e}")
            return None, str(e)

    def get_status(self) -> Dict[str, Any]:
        has_key = self.is_configured()
        has_agent = bool(settings.ELEVENLABS_AGENT_ID)
        return {
            "configured": has_key,
            "has_api_key": has_key,
            "has_agent_id": has_agent,
            "voice_id": self.default_voice_id,
            "agent_id": settings.ELEVENLABS_AGENT_ID,
            "model_id": self.default_model_id,
            "status": "ready" if has_key else "needs_api_key"
        }


elevenlabs_service = ElevenLabsService()
