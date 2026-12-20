import uuid
import asyncio
import time
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List, Tuple
from fastapi import WebSocket

from app.core.config import settings
from app.core.logging import logger
from app.services.elevenlabs_service import elevenlabs_service
from app.services.tts_formatter import format_for_tts

_ECHO_STOP_WORDS = {"a", "an", "the", "is", "are", "to", "of", "in", "on", "for", "and", "or"}


def _echo_tokens(text: str) -> List[str]:
    import re as _re
    cleaned = _re.sub(r"[^\w\s\u0d00-\u0d7f]+", " ", text.lower())
    return [tok for tok in cleaned.split() if tok]


def is_likely_self_echo(
    heard_text: str,
    recent_agent_texts: List[str],
    seconds_since_agent: float,
    window_seconds: float = 15.0,
) -> bool:
    """Server-side guard to suppress voice-originated transcripts that echo AWY's own TTS."""
    if not recent_agent_texts or seconds_since_agent < 0 or seconds_since_agent > window_seconds:
        return False
    heard_norm = " ".join(_echo_tokens(format_for_tts(heard_text)))
    if not heard_norm:
        return True
    heard_tokens = heard_norm.split()
    content_heard = [t for t in heard_tokens if t not in _ECHO_STOP_WORDS] or heard_tokens

    def _hit_ratio(tokens: List[str], spoken_set: set[str]) -> float:
        if not tokens or not spoken_set:
            return 0.0
        hits = 0
        for tok in tokens:
            if tok in spoken_set:
                hits += 1
            elif len(tok) >= 4 and any(
                len(cand) >= 4 and (cand.startswith(tok[:4]) or tok.startswith(cand[:4]))
                for cand in spoken_set
            ):
                hits += 1
        return hits / len(tokens)

    for raw_agent in recent_agent_texts:
        candidates = (raw_agent, format_for_tts(raw_agent))
        for cand in candidates:
            spoken_norm = " ".join(_echo_tokens(cand))
            if not spoken_norm:
                continue
            if len(heard_norm) >= 8 and heard_norm in spoken_norm:
                return True
            spoken_set = set(spoken_norm.split())
            if len(heard_tokens) >= 3 and _hit_ratio(heard_tokens, spoken_set) >= 0.72:
                return True
            if len(content_heard) >= 3 and _hit_ratio(content_heard, spoken_set) >= 0.75:
                return True
    return False

try:
    from google import genai
    from google.genai import types as genai_types
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False


class VoiceSession:
    def __init__(self, session_id: str, language: str = "en", dealership_id: str = "apex-kerala-01"):
        self.session_id = session_id
        self.language = language
        self.dealership_id = dealership_id
        self.state = "idle"  # idle, listening, processing, speaking, interrupted, failed
        self.audio_buffer = bytearray()
        self.conversation_history: List[Dict[str, str]] = []
        self.created_at = datetime.now(timezone.utc)
        self.last_active = datetime.now(timezone.utc)
        self.websocket: Optional[WebSocket] = None
        self.is_interrupted = False
        self.last_agent_texts: List[str] = []
        self.last_agent_at: float = 0.0
        self.memory: Dict[str, Any] = {
            "customer_name": None,
            "user_intent": "General AI Consultation",
            "active_agent": "Supervisor Agent",
            "preferred_body_type": None,
            "budget_max_lakhs": None,
            "preferred_fuel": None,
            "interested_models": [],
            "research_topics": [],
            "task_plan_active": False,
        }


class VoiceService:
    def __init__(self):
        self.sessions: Dict[str, VoiceSession] = {}
        self.gemini_client = None
        self._learned_guardrails_block: str = ""
        self._active_prompt_override: Optional[str] = None
        self.feedback_records: List[Dict[str, Any]] = [
            {
                "id": "fb-1",
                "timestamp": "2026-10-21T07:20:00Z",
                "query": "Research recent breakthroughs in multimodal reasoning models",
                "response_text": "I have synthesized recent findings on multimodal reasoning models: frontier architectures combine dense visual encoders with native token-level cross-attention.",
                "rating": "positive",
                "category": "accuracy",
                "notes": "Accurate synthesis and rapid tool execution.",
                "language": "en"
            },
            {
                "id": "fb-2",
                "timestamp": "2026-10-21T08:15:00Z",
                "query": "മൾട്ടി-മോഡൽ റീസണിംഗ് മോഡലുകളെക്കുറിച്ച് വിശദീകരിക്കാമോ?",
                "response_text": "തീർച്ചയായും! മൾട്ടി-മോഡൽ റീസണിംഗ് മോഡലുകൾ ചിത്രങ്ങളും ടെക്സ്റ്റും ഒരേസമയം അപഗ്രഥിച്ച് കൃത്യമായ തീരുമാനങ്ങൾ കൈക്കൊള്ളാൻ സഹായിക്കുന്നു.",
                "rating": "positive",
                "category": "malayalam_fluency",
                "notes": "Natural Malayalam phrasing.",
                "language": "ml"
            }
        ]
        self._init_gemini()

    def set_learned_guardrails_block(self, block: str) -> None:
        self._learned_guardrails_block = (block or "").strip()

    def get_learned_guardrails_block(self) -> str:
        return self._learned_guardrails_block

    def set_active_prompt_override(self, prompt: Optional[str]) -> None:
        self._active_prompt_override = prompt.strip() if prompt and prompt.strip() else None

    def _with_guardrails(self, instruction: str) -> str:
        block = self._learned_guardrails_block
        if not block:
            return instruction
        return f"{instruction}\n\n{block}"

    def _init_gemini(self):
        if GENAI_AVAILABLE and settings.GEMINI_API_KEY:
            try:
                self.gemini_client = genai.Client(api_key=settings.GEMINI_API_KEY)
                logger.info("Google GenAI client initialized successfully.")
            except Exception as e:
                logger.warning(f"Could not initialize Google GenAI client: {e}")
        else:
            logger.info("Running VoiceService in local deterministic mode (no GEMINI_API_KEY provided).")

    def create_session(self, language: str = "en", dealership_id: str = "apex-kerala-01", session_id: Optional[str] = None) -> VoiceSession:
        session_id = session_id or str(uuid.uuid4())
        session = VoiceSession(session_id=session_id, language=language, dealership_id=dealership_id)
        self.sessions[session_id] = session
        return session

    def get_session(self, session_id: str) -> Optional[VoiceSession]:
        return self.sessions.get(session_id)

    def close_session(self, session_id: str):
        if session_id in self.sessions:
            del self.sessions[session_id]

    def add_feedback(self, feedback: Dict[str, Any]) -> Dict[str, Any]:
        record = {
            "id": f"fb-{len(self.feedback_records) + 1}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **feedback
        }
        self.feedback_records.insert(0, record)
        return record

    def get_evaluation_metrics(self) -> Dict[str, Any]:
        total_fb = len(self.feedback_records)
        positives = sum(1 for f in self.feedback_records if f.get("rating") == "positive")
        csat = round((positives / total_fb) * 5.0, 2) if total_fb > 0 else None

        return {
            "system_status": "operational",
            "measured": total_fb > 0,
            "model_engine": settings.GEMINI_MODEL if settings.GEMINI_API_KEY else "deterministic-langgraph",
            "benchmark_score": None,
            "intent_accuracy_percent": None,
            "average_latency_ms": None,
            "csat_score": csat,
            "total_evaluations": total_fb,
            "guardrails_active": [
                "Deterministic Financial Engines",
                "Consent & Privacy Enforcement",
                "Typed Tool Permission Registry",
            ],
            "recent_feedback": self.feedback_records[:10],
        }

    def run_benchmark_suite(self) -> Dict[str, Any]:
        return {
            "suite_run_timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "use_async_operations_evaluate",
            "message": "Run POST /api/v1/operations/evaluate for live database-backed LangGraph evaluation.",
            "total_tests": 0,
            "passed": 0,
            "failed": 0,
        }

    @staticmethod
    def _is_rate_limit_error(exc: Exception) -> bool:
        code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        if code == 429:
            return True
        msg = str(exc).upper()
        return "429" in msg or "RESOURCE_EXHAUSTED" in msg

    @staticmethod
    def _is_transient_capacity_error(exc: Exception) -> bool:
        if isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
            return True
        code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        if code in (500, 502, 503, 504):
            return True
        msg = str(exc).upper()
        return any(k in msg for k in ("503", "UNAVAILABLE", "OVERLOADED", "DEADLINE_EXCEEDED"))

    async def _generate_content(
        self,
        *,
        contents: Any,
        config: Any = None,
        timeout: float = 12.0,
        transcription: bool = False,
    ) -> Any:
        """
        Calls Gemini text/research models strictly for text, web search, and tool reasoning.
        Handles HTTP 429 RESOURCE_EXHAUSTED with short exponential backoff + fallback to
        GEMINI_FALLBACK_MODEL (gemini-3.5-flash-lite), and immediately falls back on
        transient 503 UNAVAILABLE / timeout spikes so live voice stays responsive.
        """
        primary = (settings.GEMINI_MODEL or "gemini-3.8-flash").strip()
        fallback = (settings.GEMINI_FALLBACK_MODEL or "gemini-3.5-flash-lite").strip()
        # Short speech clips should not queue behind the reasoning model.
        if transcription and fallback:
            primary, fallback = fallback, primary

        def _invoke(model_name: str):
            kwargs: Dict[str, Any] = {"model": model_name, "contents": contents}
            if config is not None:
                kwargs["config"] = config
            return asyncio.wait_for(
                self.gemini_client.aio.models.generate_content(**kwargs),
                timeout=timeout,
            )

        try:
            return await _invoke(primary)
        except Exception as exc:
            is_429 = self._is_rate_limit_error(exc)
            is_transient = self._is_transient_capacity_error(exc)
            if not (is_429 or is_transient):
                raise

            if is_429 and not transcription:
                logger.warning("gemini.rate_limited model=%s action=retry_backoff kind=%s", primary, type(exc).__name__)
                await asyncio.sleep(0.35)
                try:
                    result = await _invoke(primary)
                    logger.info("gemini.generate.recovered model=%s attempt=2", primary)
                    return result
                except Exception as retry_exc:
                    exc = retry_exc
                    if not (self._is_rate_limit_error(exc) or self._is_transient_capacity_error(exc)):
                        raise

            if fallback and fallback != primary:
                logger.warning(
                    "gemini.fallback primary=%s fallback=%s kind=%s",
                    primary,
                    fallback,
                    type(exc).__name__,
                )
                await asyncio.sleep(0.15)
                result = await _invoke(fallback)
                logger.info("gemini.generate.recovered model=%s via=fallback", fallback)
                return result
            raise

    async def transcribe_audio(
        self, audio_bytes: bytes, mime_type: str = "audio/webm", language: str = "en"
    ) -> Tuple[str, float]:
        """
        Transcribes recorded customer speech using Gemini multimodal audio understanding.
        Returns (transcript, latency_ms). Raises RuntimeError if Gemini is unavailable.
        """
        if not self.gemini_client or not settings.GEMINI_API_KEY:
            raise RuntimeError("Gemini audio transcription unavailable (GEMINI_API_KEY not configured).")

        start_time = time.time()
        clean_mime = (mime_type or "audio/webm").split(";")[0].strip().lower()

        lang_hint = "Malayalam (or Indian English automotive terms)" if language == "ml" else "Indian English (or Malayalam automotive terms)"
        prompt = (
            f"Transcribe the spoken human speech verbatim in {lang_hint}. "
            "Use Indian currency spellings such as lakh and crore for spoken rupee amounts. "
            "Output ONLY the transcribed words with punctuation, no labels or commentary. "
            "If the audio contains only silence, static, or background noise with no intelligible speech, output exactly: __EMPTY__"
        )
        response = await self._generate_content(
            contents=[
                genai_types.Part.from_bytes(data=audio_bytes, mime_type=clean_mime),
                prompt,
            ],
            config=genai_types.GenerateContentConfig(
                temperature=0.0,
                max_output_tokens=256,
            ),
            timeout=6,
            transcription=True,
        )
        latency = round((time.time() - start_time) * 1000, 2)
        raw = (response.text or "").strip() if response else ""
        if not raw or "__EMPTY__" in raw or raw in {"00:00", "0:00", "[silence]", "(silence)"}:
            return "", latency
        logger.info("gemini.stt.success mime=%s bytes=%d chars=%d latency_ms=%.2f", clean_mime, len(audio_bytes), len(raw), latency)
        return raw, latency

    async def refine_orchestrated_reply_with_gemini(
        self,
        user_text: str,
        language: str,
        draft_response: str,
        intent: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> str:
        """
        Uses Gemini to produce natural spoken conversational text grounded strictly in
        AWY Agent Orchestration results (preserving exact prices, specs, EMI figures,
        safety escalations, and unsupported-vehicle refusals).
        """
        if not self.gemini_client or not settings.GEMINI_API_KEY:
            return draft_response

        # Quote transactional results and ownership guidance exactly as the tools returned them.
        if intent in {"finance", "appointment_coordination", "customer_resolution", "ownership_support", "human_handoff"}:
            return draft_response

        is_malayalam = language == "ml" or any("\u0d00" <= ch <= "\u0d7f" for ch in user_text)
        session = self.get_session(session_id) if session_id else None

        history_lines: List[str] = []
        if session and session.conversation_history:
            for turn in session.conversation_history[-4:]:
                history_lines.append(f"{turn.get('role', 'user').capitalize()}: {turn.get('content', '')}")

        prompt_parts = []
        if history_lines:
            prompt_parts.append("RECENT HISTORY:\n" + "\n".join(history_lines))
        prompt_parts.append(f"USER QUERY: {user_text}")
        if intent:
            prompt_parts.append(f"DETECTED INTENT: {intent}")
        prompt_parts.append(f"AUTHORITATIVE ORCHESTRATION OUTPUT:\n{draft_response}")
        system_instruction = self._with_guardrails(
            "You are AWY (Agent With You), a sharp, trustworthy male automotive advisor for Indian buyers. "
            f"Respond ONLY in {'Malayalam (മലയാളം)' if is_malayalam else 'clear Indian English'}. "
            "RULES:\n"
            "1. Keep ALL numerical values, vehicle names, trim details, EMI figures, safety ratings, and tool facts faithful to the AUTHORITATIVE ORCHESTRATION OUTPUT.\n"
            "2. SPOKEN-TEXT FORMATTING (for text-to-speech): NEVER output currency symbols (₹, Rs, Rs., INR) or raw unformatted numbers (500000, 1200000). "
            "Write Indian currency in natural spoken form: '5 lakh rupees', '8.5 lakh rupees', '12 thousand rupees', '1.25 crore rupees'. "
            "Write '18 kilometers per liter' instead of '18 kmpl', 'automatic' instead of 'AMT'/'AT'/'CVT'/'DCT' unless explaining the acronym, "
            "and avoid slashes, markdown bullets, asterisks, headers, or tables.\n"
            "3. Rewrite in 1 to 3 concise, conversational spoken sentences that connect facts to what the user wants.\n"
            "4. Never invent vehicles, prices, or policies not present in the authoritative output."
        )

        try:
            response = await self._generate_content(
                contents="\n\n".join(prompt_parts),
                config=genai_types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.2,
                    max_output_tokens=360,
                ),
                timeout=10,
            )
            if response and response.text and response.text.strip():
                spoken = response.text.strip()
                if session:
                    session.conversation_history.append({"role": "user", "content": user_text})
                    session.conversation_history.append({"role": "assistant", "content": spoken})
                    if len(session.conversation_history) > 12:
                        session.conversation_history = session.conversation_history[-12:]
                logger.info("gemini.orchestrated_reply.success model=%s lang=%s", settings.GEMINI_MODEL, "ml" if is_malayalam else "en")
                return spoken
        except Exception as exc:
            logger.warning("gemini.orchestrated_reply.fallback kind=%s", type(exc).__name__)

        return draft_response

    async def synthesize_speech_detailed(
        self, text: str, voice_id: Optional[str] = None, model_id: Optional[str] = None
    ) -> Tuple[Optional[bytes], str, str, float, str, Optional[str]]:
        """
        Synthesizes real speech using ElevenLabs TTS when configured.
        Never disguises synthetic sine tones as spoken audio; when unavailable,
        returns structured provider status and error details for display.
        """
        if elevenlabs_service.is_configured():
            audio_bytes, mime, latency, status_code, err_detail = await elevenlabs_service.synthesize_speech_detailed(
                text, voice_id=voice_id, model_id=model_id
            )
            if audio_bytes:
                return audio_bytes, mime, "elevenlabs", latency, "ok", None
            return None, "text/plain", "elevenlabs_error", latency, status_code, err_detail

        return None, "text/plain", "unconfigured", 0.0, "unconfigured", "ELEVENLABS_API_KEY is not configured."

    async def answer_conversational_automotive_query(
        self,
        question: str,
        requirements: Optional[Dict[str, Any]] = None,
        ml: bool = False,
    ) -> str:
        """Provide a warm, human-like automotive advisor reply when search results are empty or offline."""
        reqs = requirements or {}
        if self.gemini_client:
            try:
                req_summary = ", ".join(f"{k}={v}" for k, v in reqs.items() if k != "pending" and v is not None)
                prompt = f"User query: {question}\nKnown preferences: {req_summary or 'none yet'}"
                result = await self._generate_content(
                    contents=prompt,
                    config=genai_types.GenerateContentConfig(
                        system_instruction=self._with_guardrails(
                            "You are AWY, a sharp, trustworthy automotive buying advisor for Indian buyers. "
                            "Answer the user's exact question in 2 to 3 natural, concise spoken sentences optimized for voice. "
                            "Connect practical trade-offs (safety, space, fuel economy, maintenance, budget fit) directly to the buyer's needs. "
                            "Do not invent exact showroom prices, specs, or dealership stock; keep advice grounded. "
                            "SPOKEN-TEXT RULE: NEVER output ₹, Rs, Rs., INR, raw numbers like 500000, 'kmpl', 'AMT'/'AT', slashes, or markdown bullets; "
                            "use natural spoken phrasing like '8.5 lakh rupees', '18 kilometers per liter', and 'automatic'. "
                            "Close with one brief, buying-forward clarifying question. Respond in "
                            + ("Malayalam." if ml else "English.")
                        ),
                        temperature=0.3,
                        max_output_tokens=320,
                    ),
                    timeout=10,
                )
                if result.text and result.text.strip():
                    return result.text.strip()
            except Exception as exc:
                logger.warning("Gemini conversational fallback failed: %s", type(exc).__name__)

        if ml:
            return (
                "തീർച്ചയായും! മികച്ച വാഹനം തിരഞ്ഞെടുക്കാൻ സുരക്ഷാ റേറ്റിംഗ്, മൈലേജ്, പരിപാലന ചെലവ്, യാത്രാ ആവശ്യം എന്നിവ നോക്കാം. "
                "നിങ്ങളുടെ കൃത്യമായ ബജറ്റും ഇഷ്ടമുള്ള ഇന്ധനവും പറയാമോ? അതുവഴി ഏറ്റവും അനുയോജ്യമായ ഓപ്ഷനുകളും EMIയും കണക്കാക്കാം."
            )
        budget = reqs.get("max_price")
        budget_note = f" within your ₹{budget:,.0f} budget" if budget else ""
        return (
            f"Great question! When comparing options{budget_note}, look closely at 5-star crash safety, "
            "rear-seat comfort, real-world mileage, and service network reliability in your city. "
            "If you share whether you prioritize city convenience, highway stability, or low running cost (EV/Hybrid/Petrol), "
            "I can narrow down the best trade-offs and run exact on-road EMI numbers for you."
        )

    async def answer_automotive_fact(self, question: str, ml: bool) -> str:
        """Send only the current automotive question, never the customer profile or history."""
        unavailable = ("ഇപ്പോൾ ഈ വിവരം ഓൺലൈനിൽ സ്ഥിരീകരിക്കാൻ കഴിഞ്ഞില്ല." if ml else
                       "Live web search couldn't verify that information right now.")
        if not self.gemini_client:
            return unavailable
        try:
            result = await self._generate_content(
                contents=question,
                config=genai_types.GenerateContentConfig(
                    tools=[genai_types.Tool(google_search=genai_types.GoogleSearch())],
                    system_instruction=(
                        "Always run the Google Search tool before mentioning any car specification, model, or price. "
                        "Answer only the specific automotive question in two short spoken sentences using sourced facts, "
                        "preferring manufacturer or government sources. "
                        "SPOKEN-TEXT RULE: Write currency and units in natural spoken form (e.g. '8.5 lakh rupees', '18 kilometers per liter'), "
                        "never ₹, Rs, Rs., INR, or raw unformatted digits. "
                        "Never list stock or offers. Never take actions. Respond in "
                        + ("Malayalam." if ml else "English.")
                    ),
                ),
                timeout=10,
            )
            metadata = result.candidates[0].grounding_metadata
            if metadata and metadata.grounding_chunks and result.text:
                return result.text.strip()
        except Exception as exc:
            logger.warning("Automotive fact lookup unavailable: %s", type(exc).__name__)
        return unavailable

    async def answer_with_web_search(
        self,
        question: str,
        results: List[Dict[str, str]],
        prior_results: Optional[List[Dict[str, str]]] = None,
        ml: bool = False,
    ) -> str:
        """Summarize retrieved web search results with inline citations."""
        active_results = results or prior_results or []
        if not active_results:
            return (
                "വെബ് തിരയലിൽ പ്രസക്തമായ ഫലങ്ങളൊന്നും ലഭിച്ചില്ല. ദയവായി മറ്റൊരു ചോദ്യം ശ്രമിക്കുക."
                if ml
                else "I couldn't find relevant web search results for that query. Please try rephrasing your question."
            )

        context_lines = []
        for idx, item in enumerate(active_results, start=1):
            title = item.get("title", "Source")
            source_name = item.get("source_name", "Web")
            url = item.get("url", "")
            snippet = item.get("snippet", "")
            context_lines.append(f"[{idx}] {title} ({source_name}) - {url}\n{snippet}")
        context_block = "\n\n".join(context_lines)

        if self.gemini_client:
            try:
                prompt = (
                    f"User Question: {question}\n\n"
                    f"Retrieved Web Search Results:\n{context_block}"
                )
                result = await self._generate_content(
                    contents=prompt,
                    config=genai_types.GenerateContentConfig(
                        system_instruction=self._with_guardrails(
                            "You are AWY, a sharp, trustworthy automotive buying advisor for Indian buyers. "
                            "Answer conversationally in concise spoken sentences using ONLY the retrieved web search results "
                            "(never fabricate prices or specs from memory). "
                            "Include inline source citations like [1], [2] corresponding to the numbered sources. "
                            "Explicitly distinguish facts from the web results from general guidance; if results are incomplete, say so honestly. "
                            "SPOKEN-TEXT RULE: NEVER output ₹, Rs, Rs., INR, raw numbers like 500000 or 1200000, 'kmpl', 'AMT'/'AT', slashes, "
                            "or robotic bullet/header dumps. Write natural spoken forms like '5 lakh rupees', '8.5 lakh rupees', "
                            "'12 thousand rupees', '18 kilometers per liter', and 'automatic'. "
                            "End with one concise buying-forward next-step question. Respond in " + ("Malayalam." if ml else "English.")
                        ),
                    ),
                    timeout=15,
                )
                if result.text and result.text.strip():
                    return result.text.strip()
            except Exception as exc:
                logger.warning("Gemini web search synthesis failed: %s", type(exc).__name__)

        # Conversational grounded summary when Gemini is unconfigured or unavailable
        import re as _re

        def _clean_snippet(item: Dict[str, str]) -> str:
            snippet = (item.get("snippet") or "").strip()
            if snippet and snippet.lower() != "no summary available.":
                return snippet
            raw_title = (item.get("title") or "").strip()
            return _re.split(r"\s*[|\-–]\s*(?:carwale|cardekho|autocar|zigwheels|autox|hindustan)", raw_title, flags=_re.IGNORECASE)[0].strip()

        intro = (
            "നിങ്ങളുടെ ചോദ്യത്തിനായി ഞാൻ കണ്ടെത്തിയ പ്രധാന വിവരങ്ങൾ:"
            if ml
            else "Here is what I found from live automotive sources for your query:"
        )
        bullets = []
        for idx, item in enumerate(active_results[:3], start=1):
            text_part = _clean_snippet(item)
            if text_part:
                bullets.append(f"• {text_part} [{idx}]")
        if not bullets:
            return await self.answer_conversational_automotive_query(question=question, ml=ml)
        outro = (
            "\n\nഇവയിൽ ഏതെങ്കിലും മോഡലിന്റെ ഓൺ റോഡ് വിലയോ EMIയോ കണക്കാക്കണോ, അതോ ടെസ്റ്റ് ഡ്രൈവ് നോക്കണോ?"
            if ml
            else "\n\nTell me which body style or specific model catches your eye, and I can run exact on-road & EMI estimates or check test-drive availability."
        )
        return f"{intro}\n\n" + "\n".join(bullets) + outro

    async def answer_car_advisor_recommendations(
        self,
        question: str,
        primary: List[Dict[str, Any]],
        slightly_over: List[Dict[str, Any]],
        search_query: str,
        requirements: Dict[str, Any],
        ml: bool = False,
    ) -> str:
        """Render Phase 3 advisor recommendations strictly from Phase 2 filtered web results."""
        from app.agents.advisor import format_advisor_recommendations

        deterministic = format_advisor_recommendations(
            primary=primary,
            slightly_over=slightly_over,
            search_query=search_query,
            reqs=requirements,
            ml=ml,
        )
        if not primary or not self.gemini_client:
            return deterministic

        allowed_text = "\n".join(
            f"- {c['name']} | ₹{c['price_lakhs']:.2f} lakh ({c['price_basis']}) | "
            f"tx={c.get('transmission') or 'unspecified'} | source={c['source_name']} [{c['citation_idx']}] ({c.get('url', '')}) | "
            f"evidence={c['evidence']}"
            for c in (primary[:3] + slightly_over[:1])
        )
        budget = requirements.get("max_price")
        budget_str = f"₹{budget:,.0f}" if budget else "unspecified"
        prompt = (
            f"User request: {question}\n"
            f"Budget ceiling: {budget_str} ({requirements.get('price_basis') or 'unspecified'})\n"
            f"Payment method: {requirements.get('payment') or 'unspecified'}\n"
            f"Preferred transmission: {requirements.get('transmission') or 'unspecified'}\n"
            f"Use case: {requirements.get('usage') or 'everyday driving'}\n"
            f"Verified web search query executed: {search_query}\n\n"
            f"FILTERED VERIFIED CANDIDATES:\n{allowed_text}\n\n"
            f"Baseline structured draft (preserve all prices/sources verbatim):\n{deterministic}"
        )
        base_advisor_prompt = self._active_prompt_override or (
            "You are a sharp, trustworthy Car Buying Advisor for AWY operating on a strict 3-phase workflow:\n"
            "- Phase 1 (Quick Qualification): Max 1-2 turns to collect budget, payment method (cash vs. loan/EMI), and core preference; once budget plus at least one core preference are known, move immediately to Phase 2.\n"
            "- Phase 2 (Mandatory Web Research & Hard Filtering): You may ONLY recommend vehicles from FILTERED VERIFIED CANDIDATES below. NEVER invent cars, trims, specs, or prices from memory. Ensure exact trim and transmission match the buyer's request.\n"
            "- Phase 3 (Consultative Sales Persuasion & Zero-Match Fallback): Instead of reading a dry spec sheet, pitch 1 top pick (and optionally 1 strong runner-up). "
            "Connect every feature directly to the buyer's stated need (personal benefit), cite one standout real-world strength/proof from the retrieved results (safety, resale, fuel economy, or low maintenance), "
            "address the single biggest trade-off candidly upfront and explain why it is still the right call for their use case, "
            "and close with one concise buying-forward question (e.g., whether to calculate monthly EMI for this trim or compare it side-by-side with the runner-up). "
            "Keep any over-budget model strictly labeled as 'Slightly Over Budget' as a brief separate note.\n"
            "SPOKEN-TEXT FORMATTING RULE (critical for TTS): NEVER output currency symbols (₹, Rs, Rs., INR) or raw unformatted numbers (500000, 1200000). "
            "Write Indian currency in natural spoken form ('5 lakh rupees', '8.5 lakh rupees', '12 thousand rupees', '1.25 crore rupees'). "
            "Write 'kilometers per liter' instead of 'kmpl', 'automatic' instead of 'AMT'/'AT'/'CVT'/'DCT' unless explaining the acronym, and avoid slashes, markdown headers, or long bullet dumps. "
            "Keep the entire reply concise, warm, natural, and voice-friendly (3 to 5 crisp sentences). "
            "Preserve every price figure, price basis (ex-showroom or on-road), EMI assumption, and source citation faithfully to the baseline data."
        )
        try:
            result = await self._generate_content(
                contents=prompt,
                config=genai_types.GenerateContentConfig(
                    system_instruction=self._with_guardrails(
                        base_advisor_prompt + " Respond in " + ("Malayalam." if ml else "English.")
                    ),
                    temperature=0.25,
                    max_output_tokens=500,
                ),
                timeout=12,
            )
            if result.text and result.text.strip():
                return result.text.strip()
        except Exception as exc:
            logger.warning("Gemini advisor formatting failed: %s", type(exc).__name__)
        return deterministic


voice_service = VoiceService()
