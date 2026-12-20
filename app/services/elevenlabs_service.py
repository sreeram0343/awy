import base64
import json
from urllib.parse import urlencode
from websockets.asyncio.client import connect
import asyncio
import re
import time
from typing import Any, Dict, List, Optional, Tuple
import httpx

from app.core.config import settings
from app.core.logging import logger
from app.services.tts_formatter import format_for_tts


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


class SpeechError(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def safe_detail(value):
    text = str(value or "").replace(settings.ELEVENLABS_API_KEY or "\0", "[redacted]")
    return " ".join(text.split())[:240]


def provider_error(data, status):
    detail = data.get("detail", data) if isinstance(data, dict) else {}
    if not isinstance(detail, dict):
        detail = {}
    code = safe_detail(detail.get("status") or detail.get("error") or f"http_{status}")
    message = safe_detail(detail.get("message") or detail.get("detail") or (data.get("detail") if isinstance(data, dict) else ""))
    return SpeechError(code, f"ElevenLabs {status} ({code}): {message}".rstrip(": "))


def _extract_elevenlabs_error(response):
    try:
        data = response.json()
    except ValueError:
        data = {}
    exc = provider_error(data, response.status_code)
    return exc.code, str(exc)


class ElevenLabsService:
    def __init__(self):
        self.api_url = settings.ELEVENLABS_API_URL.rstrip("/")
        self.voice_name = None
        self.verified_identity = None

    @property
    def default_voice_id(self):
        return (settings.ELEVENLABS_VOICE_ID or "").strip()

    @property
    def default_model_id(self):
        return settings.ELEVENLABS_MODEL_ID.strip()

    def is_configured(self):
        return bool((settings.ELEVENLABS_API_KEY or "").strip())

    def _headers(self, extra=None):
        return {"xi-api-key": settings.ELEVENLABS_API_KEY or "", **(extra or {})}

    def _validate(self, voice_id=None, model_id=None):
        if not self.is_configured():
            raise SpeechError("unconfigured", "ELEVENLABS_API_KEY is missing.")
        if not self.default_voice_id:
            raise SpeechError("voice_id_missing", "ELEVENLABS_VOICE_ID is missing.")
        if not self.default_model_id:
            raise SpeechError("model_id_missing", "ELEVENLABS_MODEL_ID is missing.")
        if voice_id not in (None, self.default_voice_id) or model_id not in (None, self.default_model_id):
            raise SpeechError("override_forbidden", "Voice and model overrides are disabled.")

    async def verify_identity(self, *, refresh=False):
        expected = (self.default_voice_id, settings.ELEVENLABS_VOICE_NAME)
        if not refresh and self.verified_identity == expected:
            return
        self.verified_identity = None
        self.voice_name = None
        try:
            data = await self._get(f"voices/{self.default_voice_id}")
        except httpx.HTTPError as exc:
            raise SpeechError("network_error", f"ElevenLabs {type(exc).__name__}: {safe_detail(exc)}") from exc
        self.voice_name = safe_detail(data.get("name"))
        if data.get("voice_id") != expected[0] or not self.voice_name:
            raise SpeechError("voice_mismatch", "ElevenLabs returned an unexpected voice ID or empty name.")
        if expected[1] and self.voice_name != expected[1]:
            raise SpeechError("voice_name_mismatch", "ElevenLabs voice name does not match ELEVENLABS_VOICE_NAME.")
        self.verified_identity = expected

    def voice_settings(self):
        if self.default_model_id == "eleven_v3":
            return {"stability": 0.5, "similarity_boost": 0.85, "speed": 1.0}
        options = {"stability": 0.45, "similarity_boost": 0.85, "speed": 1.0}
        if self.default_model_id in {"eleven_multilingual_v2", "eleven_turbo_v2", "eleven_turbo_v2_5",
                                    "eleven_flash_v2", "eleven_flash_v2_5"}:
            options.update(style=0.20, use_speaker_boost=True)
        return options

    async def _http_audio(self, text, output):
        endpoint = f"{self.api_url}/text-to-speech/{self.default_voice_id}/stream"
        payload = {"text": text, "model_id": self.default_model_id, "voice_settings": self.voice_settings()}
        async with httpx.AsyncClient(timeout=15) as client:
            async with client.stream("POST", endpoint, params={"output_format": output},
                                     headers=self._headers(), json=payload) as response:
                if response.status_code != 200:
                    await response.aread()
                    raise SpeechError(*_extract_elevenlabs_error(response))
                mime = response.headers.get("content-type", "").split(";")[0].lower()
                allowed = {"audio/pcm", "audio/l16", "application/octet-stream"} if output.startswith("pcm") else {"audio/mpeg"}
                if mime not in allowed:
                    raise SpeechError("invalid_audio", f"ElevenLabs returned {mime or 'no audio type'}.")
                async for chunk in response.aiter_bytes():
                    if chunk:
                        yield chunk

    async def _socket_audio(self, text, output):
        params = urlencode({"model_id": self.default_model_id, "output_format": output})
        url = f"{self.api_url.replace('https://', 'wss://')}/text-to-speech/{self.default_voice_id}/stream-input?{params}"
        async with connect(url, additional_headers=self._headers(), open_timeout=8, close_timeout=1) as socket:
            await socket.send(json.dumps({"text": " ", "voice_settings": self.voice_settings()}))
            await socket.send(json.dumps({"text": text.strip() + " ", "flush": True}))
            await socket.send(json.dumps({"text": ""}))
            while True:
                packet = json.loads(await asyncio.wait_for(socket.recv(), timeout=15))
                if packet.get("error") or packet.get("detail"):
                    raise provider_error(packet, "WebSocket")
                if packet.get("audio"):
                    yield base64.b64decode(packet["audio"], validate=True)
                if packet.get("isFinal"):
                    break

    async def stream_audio(self, text, *, pcm=False, realtime=True):
        self._validate()
        spoken_text = format_for_tts(text)
        if not spoken_text:
            raise SpeechError("empty_text", "No speakable text provided.")
        output = "pcm_24000" if pcm else "mp3_44100_128"
        use_ws = realtime and self.default_model_id != "eleven_v3"
        transport = self._socket_audio if use_ws else self._http_audio
        start = time.perf_counter()
        first = None
        status = "cancelled"
        try:
            if settings.ELEVENLABS_VOICE_NAME:
                await self.verify_identity()
            async for chunk in transport(spoken_text, output):
                if first is None:
                    first = round((time.perf_counter() - start) * 1000, 1)
                yield chunk
            if first is None:
                raise SpeechError("invalid_audio", "ElevenLabs returned empty audio.")
            status = "101" if use_ws else "200"
        except SpeechError as exc:
            status = exc.code
            raise
        except Exception as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None) or type(exc).__name__
            raise SpeechError("network_error", f"ElevenLabs {status}: {safe_detail(exc)}") from exc
        finally:
            logger.info("tts provider=elevenlabs transport=%s voice_name=%r voice_id=%s model=%s status=%s first_audio_ms=%s latency_ms=%.1f",
                        "ws" if use_ws else "http", self.voice_name, self.default_voice_id, self.default_model_id,
                        status, first, (time.perf_counter() - start) * 1000)

    async def synthesize_speech_detailed(self, text, voice_id=None, model_id=None):
        start = time.perf_counter()
        try:
            self._validate(voice_id, model_id)
            audio = b"".join([part async for part in self.stream_audio(text, realtime=False)])
            return audio, "audio/mpeg", round((time.perf_counter()-start)*1000, 1), "ok", None
        except SpeechError as exc:
            return None, "audio/mpeg", round((time.perf_counter()-start)*1000, 1), exc.code, str(exc)

    async def check_agent(self):
        if not settings.ELEVENLABS_AGENT_ID:
            return "optional_not_configured"
        if settings.ELEVENLABS_VOICE_NAME:
            await self.verify_identity()
        agent = await self._get(f"convai/agents/{settings.ELEVENLABS_AGENT_ID}")
        tts = agent.get("conversation_config", {}).get("tts", {})
        overrides = agent.get("platform_settings", {}).get("overrides", {}).get("conversation_config_override", {})
        if tts.get("voice_id") != self.default_voice_id:
            return "agent_voice_mismatch"
        if overrides.get("tts", {}).get("voice_id"):
            return "agent_voice_override_enabled"
        return "ok"

    async def _get(self, path):
        async with httpx.AsyncClient(timeout=8) as client:
            res = await client.get(f"{self.api_url}/{path}", headers=self._headers())
            if res.status_code != 200:
                raise SpeechError(*_extract_elevenlabs_error(res))
            return res.json()

    async def _conversation_credential(
        self, agent_id: Optional[str], path: str, field: str
    ) -> Tuple[Optional[str], Optional[str]]:
        if not self.is_configured():
            return None, "unconfigured: ELEVENLABS_API_KEY is missing."
        target_agent = (agent_id or settings.ELEVENLABS_AGENT_ID or "").strip()
        if not target_agent:
            return None, "agent_unavailable: ELEVENLABS_AGENT_ID is missing."
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                response = await client.get(
                    f"{self.api_url}/convai/conversation/{path}",
                    headers=self._headers(), params={"agent_id": target_agent},
                )
            if response.status_code != 200:
                code, message = _extract_elevenlabs_error(response)
                return None, f"{code}: {message}"
            data = response.json()
            value = data.get(field) if isinstance(data, dict) else None
            if isinstance(value, str) and value.strip():
                return value, None
            return None, "invalid_response: ElevenLabs returned an empty credential."
        except (httpx.HTTPError, ValueError) as exc:
            return None, f"provider_error: {type(exc).__name__}"

    async def get_signed_conversation_url(
        self, agent_id: Optional[str] = None
    ) -> Tuple[Optional[str], Optional[str]]:
        return await self._conversation_credential(agent_id, "get-signed-url", "signed_url")

    async def get_conversation_token(
        self, agent_id: Optional[str] = None
    ) -> Tuple[Optional[str], Optional[str]]:
        return await self._conversation_credential(agent_id, "token", "token")

    async def verify_provider_capabilities(self):
        report = {"ready_for_tts": False, "ready_for_agent_sdk": False}
        try:
            self._validate()
        except SpeechError as exc:
            return {**report, "voice_status": exc.code}
        for key, path in (("voice", f"voices/{self.default_voice_id}"), ("model", "models"),
                          ("subscription", "user/subscription"), ("agent", None)):
            try:
                status = "ok"
                if key == "voice":
                    await self.verify_identity(refresh=True)
                    report["voice_name"] = self.voice_name
                elif key == "agent":
                    status = await self.check_agent()
                    if status == "ok":
                        token, err = await self.get_conversation_token()
                        report["ready_for_agent_sdk"] = bool(token)
                        if not token:
                            status = err
                else:
                    data = await self._get(path)
                    if key == "model":
                        if not any(m["model_id"] == self.default_model_id and m.get("can_do_text_to_speech") for m in data):
                            status = "unsupported_model"
                    else:
                        report["tier"] = data.get("tier")
                        report["limit"] = data["character_limit"]
                        report["remaining"] = max(0, data["character_limit"] - data["character_count"])
                report[key + "_status"] = status
            except SpeechError as exc:
                report[key + "_status"] = str(exc)
            except Exception as exc:
                report[key + "_status"] = safe_detail(exc)
        audio, _, latency, code, error = await self.synthesize_speech_detailed("Hello, how can I help?")
        report.update(tts_status=error or code, latency_ms=latency,
                      ready_for_tts=bool(audio and report["voice_status"] == report["model_status"] == "ok"))
        return report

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
            "provider_status": "configured" if has_key and has_voice else ("voice_id_missing" if has_key else "unconfigured"),
            "status": "configured" if (has_key and has_voice) else ("needs_voice_id" if has_key else "needs_api_key"),
        }


elevenlabs_service = ElevenLabsService()
