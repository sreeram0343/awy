import time

import pytest

from app.api.v1.endpoints.voice import _execute_ws_turn
from app.services.voice_service import is_likely_self_echo, voice_service


def test_is_likely_self_echo_catches_exact_fuzzy_and_spoken_currency():
    agent_replies = [
        "My top pick is Hyundai Exter SX AMT at ₹8,95,000 ex-showroom with 18 kmpl mileage."
    ]
    # Exact substring echo
    assert is_likely_self_echo("Hyundai Exter SX AMT at", agent_replies, seconds_since_agent=1.2)
    # Fuzzy ASR echo ("extra" for "exter", "automatic" normalized from "AMT")
    assert is_likely_self_echo(
        "top pick is hyundai extra automatic 8.95 lakh rupees",
        agent_replies,
        seconds_since_agent=2.0,
    )
    # Outside the suppression window -> allowed
    assert not is_likely_self_echo(
        "Hyundai Exter SX AMT at",
        agent_replies,
        seconds_since_agent=20.0,
    )


def test_is_likely_self_echo_allows_genuine_user_barge_in():
    agent_replies = ["What budget works best for you, and do you prefer manual or automatic?"]
    assert not is_likely_self_echo("15 lakh", agent_replies, seconds_since_agent=0.5)
    assert not is_likely_self_echo("Under 10 lakh on-road Kochi", agent_replies, seconds_since_agent=0.5)
    assert not is_likely_self_echo("Compare Tata Nexon and Brezza", agent_replies, seconds_since_agent=0.5)
    assert not is_likely_self_echo("EMI", agent_replies, seconds_since_agent=0.5)


class _DummyWS:
    def __init__(self):
        self.events = []

    async def send_json(self, payload):
        self.events.append(payload)


@pytest.mark.asyncio
async def test_ws_turn_suppresses_voice_self_echo_but_allows_typed():
    session = voice_service.create_session(session_id="echo-ws-test")
    try:
        session.last_agent_texts = [
            "My top pick is Hyundai Exter SX AMT at ₹8,95,000 ex-showroom."
        ]
        session.last_agent_at = time.monotonic()

        ws = _DummyWS()
        await _execute_ws_turn(
            ws,
            session,
            "my top pick is hyundai extra automatic",
            "en",
            {"type": "text_input", "source": "voice", "turn_id": 2, "muted": True},
        )
        event_types = [e["type"] for e in ws.events]
        assert "echo_suppressed" in event_types
        assert "agent_transcript" not in event_types
        assert ws.events[-1]["state"] == "listening"
    finally:
        voice_service.close_session("echo-ws-test")
