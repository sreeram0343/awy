import pytest

from app.agents import advisor
from app.services.elevenlabs_service import ElevenLabsService, SpeechError
from app.services.tts_formatter import format_for_tts


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Rs 500000", "5 lakh rupees"),
        ("₹5,00,000", "5 lakh rupees"),
        ("Rs 850000", "8.5 lakh rupees"),
        ("₹8,50,000", "8.5 lakh rupees"),
        ("Rs 12000", "12 thousand rupees"),
        ("₹12,000", "12 thousand rupees"),
        ("₹1,25,00,000", "1.25 crore rupees"),
        ("Rs. 9.40 lakh", "9.4 lakh rupees"),
        ("INR 1200000", "12 lakh rupees"),
        ("Price is 500000 ex-showroom", "Price is 5 lakh ex-showroom"),
    ],
)
def test_indian_currency_and_numbers_spoken_form(raw: str, expected: str):
    assert format_for_tts(raw) == expected


def test_automotive_units_acronyms_and_markdown_cleanup():
    raw = (
        "### Top Pick: Hyundai Exter SX AMT\n"
        "- **Price & Source:** ₹9.40 lakh (ex-showroom) — [CarDekho](https://cardekho.com) [1]\n"
        "- Mileage: 18 kmpl, daily run 50 km/day, city/highway use.\n"
        "- Gearbox: AMT/AT or MT options. Est. EMI: ₹15,000/month at 9.5% p.a."
    )
    spoken = format_for_tts(raw)
    assert "₹" not in spoken
    assert "Rs" not in spoken
    assert "kmpl" not in spoken.lower()
    assert "https://" not in spoken
    assert "[1]" not in spoken
    assert "###" not in spoken
    assert "9.4 lakh rupees" in spoken
    assert "18 kilometers per liter" in spoken
    assert "50 kilometers per day" in spoken
    assert "city or highway" in spoken
    assert "automatic or automatic" not in spoken
    assert "automatic" in spoken
    assert "manual" in spoken
    assert "estimated EMI: 15 thousand rupees per month at 9.5% per year" in spoken


def test_malayalam_text_preserved_and_unit_safe():
    raw = "### മികച്ച തിരഞ്ഞെടുപ്പ്: **Hyundai Exter** — ₹9.40 ലക്ഷം [1]"
    spoken = format_for_tts(raw)
    assert "മികച്ച തിരഞ്ഞെടുപ്പ്" in spoken
    assert "ലക്ഷം" in spoken
    assert "₹" not in spoken
    assert "rupees" not in spoken.lower()
    assert "[1]" not in spoken


def test_format_for_tts_empty_and_whitespace():
    assert format_for_tts("") == ""
    assert format_for_tts("   ") == ""


@pytest.mark.asyncio
async def test_elevenlabs_stream_audio_normalizes_for_http_and_ws(monkeypatch):
    from app.core.config import settings

    svc = ElevenLabsService()
    monkeypatch.setattr(svc, "_validate", lambda *a, **kw: None)
    monkeypatch.setattr(settings, "ELEVENLABS_MODEL_ID", "eleven_multilingual_v2")

    seen_http: list[str] = []
    seen_ws: list[str] = []

    async def fake_http(text: str, output: str):
        seen_http.append(text)
        yield b"mp3-bytes"

    async def fake_ws(text: str, output: str):
        seen_ws.append(text)
        yield b"pcm-bytes"

    monkeypatch.setattr(svc, "_http_audio", fake_http)
    monkeypatch.setattr(svc, "_socket_audio", fake_ws)

    raw_reply = "Top pick is ₹8,50,000 (18 kmpl, AMT) with Rs 12000/month EMI."
    chunks_http = [c async for c in svc.stream_audio(raw_reply, realtime=False)]
    chunks_ws = [c async for c in svc.stream_audio(raw_reply, realtime=True)]

    assert chunks_http == [b"mp3-bytes"]
    assert chunks_ws == [b"pcm-bytes"]
    assert len(seen_http) == 1
    assert seen_http == seen_ws
    sent = seen_http[0]
    assert "8.5 lakh rupees" in sent
    assert "18 kilometers per liter" in sent
    assert "automatic" in sent
    assert "12 thousand rupees per month" in sent
    assert "₹" not in sent
    assert "Rs " not in sent


@pytest.mark.asyncio
async def test_elevenlabs_stream_audio_rejects_empty_text(monkeypatch):
    svc = ElevenLabsService()
    monkeypatch.setattr(svc, "_validate", lambda *a, **kw: None)
    with pytest.raises(SpeechError) as exc:
        _ = [c async for c in svc.stream_audio("   ", realtime=False)]
    assert exc.value.code == "empty_text"


def test_advisor_recommendations_persuasive_structure_and_tts_output():
    primary = [
        {
            "name": "Hyundai Exter SX AMT",
            "price_inr": 895000.0,
            "price_lakhs": 8.95,
            "price_basis": "ex-showroom",
            "transmission": "Automatic",
            "source_name": "cardekho.com",
            "url": "https://cardekho.com/exter",
            "citation_idx": 1,
            "evidence": "Hyundai Exter SX AMT ₹8.95 lakh ex-showroom",
        },
        {
            "name": "Maruti Ignis Zeta AMT",
            "price_inr": 780000.0,
            "price_lakhs": 7.80,
            "price_basis": "ex-showroom",
            "transmission": "Automatic",
            "source_name": "carwale.com",
            "url": "https://carwale.com/ignis",
            "citation_idx": 2,
            "evidence": "Maruti Ignis Zeta AMT ₹7.80 lakh ex-showroom",
        },
    ]
    reqs = {"max_price": 1000000.0, "transmission": "Automatic", "payment": "emi", "usage": "city driving"}
    reply = advisor.format_advisor_recommendations(primary, [], "Automatic SUV under 10 lakh", reqs)
    assert "Top Pick: Hyundai Exter SX AMT" in reply
    assert "Runner-Up: Maruti Ignis Zeta AMT" in reply
    assert "compare it side-by-side with the runner-up" in reply

    spoken = format_for_tts(reply)
    assert "₹" not in spoken
    assert "8.95 lakh rupees" in spoken
    assert "7.8 lakh rupees" in spoken
    assert "automatic" in spoken.lower()
