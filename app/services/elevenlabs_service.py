import asyncio
import re
import time
<<<<<<< HEAD
from typing import Optional, Tuple, Dict, Any, List
=======
from typing import Any, Dict, Optional, Tuple
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
import httpx

from app.core.config import settings
from app.core.logging import logger


<<<<<<< HEAD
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
=======
def _extract_elevenlabs_error(response: httpx.Response) -> Tuple[str, str]:
    """Extracts a normalized non-secret error code and short safe description from ElevenLabs HTTP errors."""
    code = f"http_{response.status_code}"
    detail_msg = ""
    try:
        detail = response.json()["detail"]
        value = detail.get("status")
        if value in ("quota_exceeded", "missing_permissions", "invalid_api_key",
                     "voice_not_found", "model_not_found", "rate_limit_exceeded"):
            code = value
        raw_msg = str(detail.get("message") or "")
        if "quota of 0" in raw_msg.lower():
            detail_msg = "ElevenLabs API key has a 0-credit quota cap (0 credits allocated to this key). Raise the key credit limit or replace ELEVENLABS_API_KEY in .env."
        elif value == "quota_exceeded":
            detail_msg = "ElevenLabs account or key credits exhausted (quota_exceeded)."
    except (ValueError, KeyError, TypeError, AttributeError):
        pass
    return code, detail_msg or f"ElevenLabs request failed ({code})."
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c


class ElevenLabsService:
    """
    ElevenLabs Conversational AI & TTS integration service.
    Handles WebSocket signed URLs, WebRTC conversation tokens, TTS audio synthesis,
    and structured non-secret capability verification.
    """

    def __init__(self):
        self.api_url = settings.ELEVENLABS_API_URL.rstrip("/")
        self.last_provider_status: str = "unconfigured" if not self.is_configured() else "unknown"
        self.retry_after = 0.0
        self._retry_key_sig: Optional[Tuple[str, str, str]] = None
        self.last_error_detail: Optional[str] = None

    @property
    def default_voice_id(self) -> str:
        return (settings.ELEVENLABS_VOICE_ID or "").strip()

    @property
    def default_model_id(self) -> str:
        return (settings.ELEVENLABS_MODEL_ID or "eleven_multilingual_v2").strip()

    def is_configured(self) -> bool:
        return bool(settings.ELEVENLABS_API_KEY and settings.ELEVENLABS_API_KEY.strip())

    def has_voice_id(self, voice_id: Optional[str] = None) -> bool:
        return bool((voice_id if voice_id is not None else self.default_voice_id).strip())

    def _headers(self, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        headers = {"xi-api-key": settings.ELEVENLABS_API_KEY or ""}
        if extra:
            headers.update(extra)
        return headers

    async def synthesize_speech_detailed(
        self,
        text: str,
        voice_id: Optional[str] = None,
        model_id: Optional[str] = None,
    ) -> Tuple[Optional[bytes], str, float, str, Optional[str]]:
        """
        Synthesizes speech using ElevenLabs TTS REST API.
        Returns (audio_bytes, content_type, latency_ms, provider_status, error_detail).
        """
        start_time = time.time()
        if not self.is_configured():
            self.last_provider_status = "unconfigured"
            self.last_error_detail = "ELEVENLABS_API_KEY is not configured in backend .env."
            return None, "text/plain", 0.0, "unconfigured", self.last_error_detail

        target_voice = (voice_id if voice_id is not None else self.default_voice_id).strip()
        if not target_voice:
            self.last_provider_status = "voice_id_missing"
            self.last_error_detail = "ELEVENLABS_VOICE_ID is not configured in backend .env."
            logger.warning("elevenlabs.tts.error voice_id=missing error_code=voice_id_missing")
            return None, "text/plain", 0.0, "voice_id_missing", self.last_error_detail

        target_model = (model_id if model_id is not None else self.default_model_id).strip()
        endpoint = f"{self.api_url}/text-to-speech/{target_voice}"

        payload = {
            "text": text,
            "model_id": target_model,
            "voice_settings": {
                "stability": 0.5,
                "similarity_boost": 0.75,
                "style": 0.0,
                "use_speaker_boost": True,
            },
        }

<<<<<<< HEAD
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
=======
        try:
            async with httpx.AsyncClient(timeout=14.0) as client:
                response = await client.post(
                    endpoint,
                    json=payload,
                    headers=self._headers({"Content-Type": "application/json", "Accept": "audio/mpeg"}),
                )
                latency = round((time.time() - start_time) * 1000, 2)

                if response.status_code == 200 and response.content and response.headers.get("content-type", "").split(";")[0] == "audio/mpeg":
                    self.last_provider_status = "ok"
                    self.last_error_detail = None
                    logger.info(
                        "elevenlabs.tts.success voice_id=%s model_id=%s bytes=%d latency_ms=%.2f",
                        target_voice,
                        target_model,
                        len(response.content),
                        latency,
                    )
                    return response.content, "audio/mpeg", latency, "ok", None

                code, msg = _extract_elevenlabs_error(response)
                self.last_provider_status = code
                self.last_error_detail = msg
                logger.warning(
                    "elevenlabs.tts.error voice_id=%s model_id=%s http_status=%d error_code=%s latency_ms=%.2f detail=%s",
                    target_voice,
                    target_model,
                    response.status_code,
                    code,
                    latency,
                    msg,
                )
                return None, "audio/mpeg", latency, code, msg
        except Exception as exc:
            latency = round((time.time() - start_time) * 1000, 2)
            self.last_provider_status = "network_error"
            self.last_error_detail = f"ElevenLabs request failed: {type(exc).__name__}"
            logger.error(
                "elevenlabs.tts.network_error voice_id=%s model_id=%s exc=%s latency_ms=%.2f",
                target_voice,
                target_model,
                type(exc).__name__,
                latency,
            )
            return None, "audio/mpeg", latency, "network_error", self.last_error_detail

    async def synthesize_speech(
        self,
        text: str,
        voice_id: Optional[str] = None,
        model_id: Optional[str] = None,
    ) -> Tuple[Optional[bytes], str, float]:
        audio_bytes, mime, latency, _, _ = await self.synthesize_speech_detailed(
            text=text, voice_id=voice_id, model_id=model_id
        )
        return audio_bytes, mime, latency
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c

    async def get_signed_conversation_url(
        self, agent_id: Optional[str] = None
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Brokers an ephemeral WebSocket signed URL for ElevenLabs Conversational AI.
        Uses official /v1/convai/conversation/get-signed-url without exposing keys.
        """
        if not self.is_configured():
            return None, "ELEVENLABS_API_KEY is not configured in backend environment."

        target_agent = (agent_id or settings.ELEVENLABS_AGENT_ID or "").strip()
        if not target_agent:
            return None, "ELEVENLABS_AGENT_ID is not configured."

        endpoint = f"{self.api_url}/convai/conversation/get-signed-url"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                res = await client.get(
                    endpoint,
                    headers=self._headers(),
                    params={"agent_id": target_agent},
                )
                if res.status_code == 200:
                    signed_url = res.json().get("signed_url")
                    logger.info("elevenlabs.convai.signed_url.success agent_id=%s", target_agent)
                    return signed_url, None
                code, msg = _extract_elevenlabs_error(res)
                logger.warning(
                    "elevenlabs.convai.signed_url.error agent_id=%s http_status=%d error_code=%s",
                    target_agent,
                    res.status_code,
                    code,
                )
                return None, f"{code}: {msg}"
        except Exception as exc:
            logger.error("elevenlabs.convai.signed_url.network_error exc=%s", type(exc).__name__)
            return None, f"network_error: {type(exc).__name__}"

    async def get_conversation_token(
        self, agent_id: Optional[str] = None
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Brokers an ephemeral WebRTC conversation token via /v1/convai/conversation/token.
        """
        if not self.is_configured():
            return None, "ELEVENLABS_API_KEY is not configured in backend environment."

        target_agent = (agent_id or settings.ELEVENLABS_AGENT_ID or "").strip()
        if not target_agent:
            return None, "ELEVENLABS_AGENT_ID is not configured."

        endpoint = f"{self.api_url}/convai/conversation/token"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                res = await client.get(
                    endpoint,
                    headers=self._headers(),
                    params={"agent_id": target_agent},
                )
                if res.status_code == 200:
                    token = res.json().get("token")
                    logger.info("elevenlabs.convai.token.success agent_id=%s", target_agent)
                    return token, None
                code, msg = _extract_elevenlabs_error(res)
                logger.warning(
                    "elevenlabs.convai.token.error agent_id=%s http_status=%d error_code=%s",
                    target_agent,
                    res.status_code,
                    code,
                )
                return None, f"{code}: {msg}"
        except Exception as exc:
            logger.error("elevenlabs.convai.token.network_error exc=%s", type(exc).__name__)
            return None, f"network_error: {type(exc).__name__}"

    async def verify_provider_capabilities(self) -> Dict[str, Any]:
        """
        Probes ElevenLabs voice, model, TTS quota, and Conversational AI agent permissions
        without logging or returning secret keys/tokens.
        """
        has_gemini = bool(settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip())
        voice_id = self.default_voice_id or None
        model_id = self.default_model_id

        if not self.is_configured():
            return {
                "configured": False,
                "llm_provider": settings.LLM_PROVIDER,
                "llm_model": settings.GEMINI_MODEL,
                "gemini_configured": has_gemini,
                "tts_provider": "elevenlabs",
                "voice_id": voice_id,
                "agent_id": settings.ELEVENLABS_AGENT_ID,
                "model_id": model_id,
                "tts_status": "unconfigured",
                "convai_status": "optional_not_used",
                "models_status": "unconfigured",
                "voice_status": "unconfigured" if voice_id else "voice_id_missing",
                "ready_for_agent_sdk": False,
                "ready_for_tts": False,
                "message": "ELEVENLABS_API_KEY is not configured; custom voice TTS is unavailable (text responses active).",
            }

        results: Dict[str, Any] = {
            "configured": bool(voice_id),
            "llm_provider": settings.LLM_PROVIDER,
            "llm_model": settings.GEMINI_MODEL,
            "gemini_configured": has_gemini,
            "tts_provider": "elevenlabs",
            "voice_id": voice_id,
            "agent_id": settings.ELEVENLABS_AGENT_ID,
            "model_id": model_id,
            "tts_status": "unknown",
            "convai_status": "optional_not_configured" if not settings.ELEVENLABS_AGENT_ID else "unknown",
            "models_status": "unknown",
            "voice_status": "voice_id_missing" if not voice_id else "unknown",
            "ready_for_agent_sdk": False,
            "ready_for_tts": False,
            "message": "",
        }

        async with httpx.AsyncClient(timeout=8.0) as client:
            if settings.ELEVENLABS_AGENT_ID:
                try:
                    r_conv = await client.get(
                        f"{self.api_url}/convai/conversation/get-signed-url",
                        headers=self._headers(),
                        params={"agent_id": settings.ELEVENLABS_AGENT_ID},
                    )
                    if r_conv.status_code == 200 and r_conv.json().get("signed_url"):
                        results["convai_status"] = "ok"
                        results["ready_for_agent_sdk"] = True
                    else:
                        code, msg = _extract_elevenlabs_error(r_conv)
                        results["convai_status"] = code
                        results["convai_detail"] = msg
                except Exception as exc:
                    results["convai_status"] = f"network_error:{type(exc).__name__}"

            try:
                r_models = await client.get(f"{self.api_url}/models", headers=self._headers())
                if r_models.status_code == 200:
                    ids = [m.get("model_id") for m in r_models.json() if isinstance(m, dict)]
                    results["models_status"] = "ok" if model_id in ids else f"model_not_listed:{model_id}"
                else:
                    code, _ = _extract_elevenlabs_error(r_models)
                    results["models_status"] = code
            except Exception as exc:
                results["models_status"] = f"network_error:{type(exc).__name__}"

            if voice_id:
                try:
                    r_voice = await client.get(
                        f"{self.api_url}/voices/{voice_id}",
                        headers=self._headers(),
                    )
                    if r_voice.status_code == 200:
                        results["voice_status"] = "ok"
                    else:
                        code, _ = _extract_elevenlabs_error(r_voice)
                        results["voice_status"] = code
                except Exception as exc:
                    results["voice_status"] = f"network_error:{type(exc).__name__}"

        _, _, _, tts_code, tts_detail = await self.synthesize_speech_detailed("Test")
        results["tts_status"] = tts_code
        results["ready_for_tts"] = tts_code == "ok"
        if tts_detail:
            results["tts_detail"] = tts_detail

        if results["ready_for_tts"]:
            results["message"] = f"ElevenLabs custom voice ({voice_id}) with {model_id} is active and ready."
        else:
            results["message"] = (
                f"ElevenLabs custom voice ({voice_id or 'missing'}) unavailable ({results['tts_status']}). "
                "AWY will show text responses without substituting a fallback voice."
            )

        logger.info(
            "elevenlabs.verify completed voice_id=%s model_id=%s tts_status=%s convai_status=%s",
            voice_id or "missing",
            model_id,
            results["tts_status"],
            results["convai_status"],
        )
        return results

    def get_status(self) -> Dict[str, Any]:
        has_key = self.is_configured()
        has_voice = bool(self.default_voice_id)
        has_agent = bool(settings.ELEVENLABS_AGENT_ID)
        return {
            "configured": has_key and has_voice,
            "has_api_key": has_key,
            "has_agent_id": has_agent,
            "voice_id": self.default_voice_id or None,
            "agent_id": settings.ELEVENLABS_AGENT_ID,
            "model_id": self.default_model_id,
            "tts_provider": "elevenlabs",
            "llm_provider": settings.LLM_PROVIDER,
            "llm_model": settings.GEMINI_MODEL,
            "provider_status": self.last_provider_status,
            "error_detail": self.last_error_detail,
            "status": "ready" if (has_key and has_voice) else ("needs_voice_id" if has_key else "needs_api_key"),
        }


elevenlabs_service = ElevenLabsService()
