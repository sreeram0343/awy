"""Prosody-safe sentence aggregator for ElevenLabs streaming TTS.

Buffers streamed or complete LLM text, strips markdown/emojis/bullets, protects
abbreviations and decimals (e.g. V.I.N. -> VIN, 2.5L, $34.5k), enforces a minimum
sentence length of 10 characters for natural ElevenLabs prosody, lowers the flush
threshold when network jitter is high, and supports instant purge on barge-in.
"""
from __future__ import annotations

import re
from typing import List

from app.services.tts_formatter import format_for_tts

_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002700-\U000027BF"
    "\U00002600-\U000026FF"
    "]+",
    flags=re.UNICODE,
)
_DOTTED_ABBR_RE = re.compile(r"\b(?:[A-Za-z]\.){2,}[A-Za-z]?\.?")
_NUMBERED_LIST_RE = re.compile(r"^\s*\d+[.)]\s+", flags=re.MULTILINE)
_TABLE_SEP_RE = re.compile(r"^\s*\|?[\s:\-|]+\|[\s:\-|]*$", flags=re.MULTILINE)

# Temporarily protect decimal points and common title abbreviations from splitting.
_DECIMAL_DOT_RE = re.compile(r"(?<=\d)\.(?=\d)")
_TITLE_DOT_RE = re.compile(r"\b(Mr|Mrs|Ms|Dr|St|vs|approx|est)\.", re.IGNORECASE)
_DOT_PLACEHOLDER = "\u0000"


def clean_for_streaming_voice(text: str) -> str:
    """Normalize text for ElevenLabs Flash streaming with zero markdown or emojis."""
    if not text:
        return ""
    out = _EMOJI_RE.sub(" ", text)
    out = _TABLE_SEP_RE.sub(" ", out)
    out = _NUMBERED_LIST_RE.sub("", out)
    out = out.replace("|", ", ")
    # Collapse dotted abbreviations like V.I.N. -> VIN so SentenceAggregator never splits mid-word.
    out = _DOTTED_ABBR_RE.sub(lambda m: m.group(0).replace(".", ""), out)
    out = format_for_tts(out)
    out = re.sub(r"\s+", " ", out).strip()
    return out


class SentenceAggregator:
    """Chunks text into prosody-safe spoken sentences >= min_chars for ElevenLabs TTS."""

    def __init__(
        self,
        *,
        min_chars: int = 10,
        jitter_high: bool = False,
        jitter_flush_chars: int = 22,
    ) -> None:
        self.min_chars = max(10, int(min_chars))
        self.jitter_high = bool(jitter_high)
        self.jitter_flush_chars = max(self.min_chars, int(jitter_flush_chars))
        self._buffer: str = ""

    def purge(self) -> None:
        """Immediately discard queued text on user barge-in."""
        self._buffer = ""

    def feed(self, token_chunk: str) -> List[str]:
        """Append incoming text and return any ready, prosody-safe chunks."""
        if not token_chunk:
            return []
        self._buffer += token_chunk
        return self._drain(final=False)

    def flush(self) -> List[str]:
        """Flush all remaining buffered text at turn end, merging tiny tails."""
        return self._drain(final=True)

    def aggregate(self, full_text: str) -> List[str]:
        """Convenience helper for turning a completed response into TTS-ready chunks."""
        self.purge()
        chunks = self.feed(full_text)
        chunks.extend(self.flush())
        return chunks

    def _split_candidates(self, text: str) -> List[str]:
        protected = _DECIMAL_DOT_RE.sub(_DOT_PLACEHOLDER, text)
        protected = _TITLE_DOT_RE.sub(lambda m: m.group(1) + _DOT_PLACEHOLDER, protected)
        if self.jitter_high:
            pattern = re.compile(r"(?<=[.!?])\s+|(?<=[,;—])\s+(?=.{6,})")
        else:
            pattern = re.compile(r"(?<=[.!?])\s+")
        parts = [p.replace(_DOT_PLACEHOLDER, ".").strip() for p in pattern.split(protected)]
        return [p for p in parts if p]

    def _drain(self, *, final: bool) -> List[str]:
        cleaned = clean_for_streaming_voice(self._buffer)
        if not cleaned:
            if final:
                self._buffer = ""
            return []

        parts = self._split_candidates(cleaned)
        if not parts:
            if final:
                self._buffer = ""
            return []

        ready: List[str] = []
        pending_parts = parts if final else parts[:-1]
        tail = "" if final else parts[-1]

        carry = ""
        for part in pending_parts:
            candidate = f"{carry} {part}".strip() if carry else part
            if len(candidate) < self.min_chars:
                carry = candidate
                continue
            if self.jitter_high and len(candidate) >= self.jitter_flush_chars:
                ready.append(candidate)
                carry = ""
            else:
                ready.append(candidate)
                carry = ""

        if final:
            if carry:
                if ready:
                    ready[-1] = f"{ready[-1]} {carry}".strip()
                else:
                    ready.append(carry)
            self._buffer = ""
        else:
            # Keep the unfinished clause (plus any sub-10-char fragment) buffered.
            if self.jitter_high and len(tail) >= self.jitter_flush_chars and tail.endswith((",", ";", "—")):
                candidate = f"{carry} {tail}".strip() if carry else tail
                ready.append(candidate)
                self._buffer = ""
            else:
                self._buffer = f"{carry} {tail}".strip() if carry else tail

        return ready
