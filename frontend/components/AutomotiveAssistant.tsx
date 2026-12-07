"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { API_V1_BASE, getWebSocketOrigin } from "../lib/api";
import { Vehicle, VehicleCard } from "./VehicleCard";
import { SendIcon, VoiceIcon } from "./AwyIcons";

export type VoiceLifecycleState =
  | "Ready"
  | "Connecting"
  | "Listening"
  | "Processing"
  | "Searching vehicles"
  | "Calculating"
  | "Awaiting confirmation"
  | "Speaking"
  | "Interrupted"
  | "Error";

export interface ConversationTurn {
  id: string;
  sender: "user" | "assistant";
  text: string;
  timestamp: string;
  vehicles?: Vehicle[];
  intent?: string;
  feedbackRating?: "positive" | "negative";
}

interface AutomotiveAssistantProps {
  sessionId: string;
  language: "en" | "ml";
  setLanguage: (lang: "en" | "ml") => void;
  conversation: ConversationTurn[];
  onAppendTurn: (turn: ConversationTurn) => void;
  onRateTurn: (turnId: string, rating: "positive" | "negative") => void;
  onClearConversation: () => void;
  externalPrompt: string | null;
  onClearExternalPrompt: () => void;
  onSelectVehicleForDetails: (v: Vehicle) => void;
  onSelectVehicleForEMI: (v: Vehicle) => void;
  onSelectVehicleForTestDrive: (v: Vehicle) => void;
  onToggleCompare: (v: Vehicle) => void;
  onOpenCompare: () => void;
  comparingVehicles: Vehicle[];
  favourites: string[];
  onToggleFavourite: (v: Vehicle) => void;
  onOpenVoiceSettings: () => void;
}

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  isFinal?: boolean;
  0: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionEventLike {
  resultIndex?: number;
  results: SpeechRecognitionResultLike[];
}

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onstart: (() => void) | null;
  onresult: ((e: SpeechRecognitionEventLike) => void) | null;
  onerror: ((e: { error?: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}

const SUGGESTED_QUERIES = [
  "Find the right car for me.",
  "Compare these two motorcycles.",
  "Calculate my monthly EMI.",
  "Arrange a test drive.",
  "When should I service my vehicle?",
  "Explain my warranty coverage.",
  "Help me resolve a service complaint.",
];

function splitSentencesForSpeech(text: string, maxChars = 240): string[] {
  const cleaned = text.replace(/\s+/g, " ").trim();
  if (!cleaned) return [];
  if (cleaned.length <= maxChars) return [cleaned];
  const parts = cleaned.split(/(?<=[.!?।])\s+/);
  const chunks: string[] = [];
  let buf = "";
  for (const p of parts) {
    if (!p) continue;
    if ((buf ? buf.length + 1 : 0) + p.length <= maxChars) {
      buf = buf ? `${buf} ${p}` : p;
    } else {
      if (buf) chunks.push(buf);
      buf = p;
    }
  }
  if (buf) chunks.push(buf);
  return chunks;
}

export const AutomotiveAssistant: React.FC<AutomotiveAssistantProps> = ({
  sessionId,
  language,
  setLanguage,
  conversation,
  onAppendTurn,
  onRateTurn,
  onClearConversation,
  externalPrompt,
  onClearExternalPrompt,
  onSelectVehicleForDetails,
  onSelectVehicleForEMI,
  onSelectVehicleForTestDrive,
  onToggleCompare,
  onOpenCompare,
  comparingVehicles,
  favourites,
  onToggleFavourite,
  onOpenVoiceSettings,
}) => {
  const [inputText, setInputText] = useState("");
  const [interimTranscript, setInterimTranscript] = useState("");
  const [micLevel, setMicLevel] = useState(0);
  const [voiceState, setVoiceState] = useState<VoiceLifecycleState>("Ready");
  const [isMuted, setIsMuted] = useState(false);
  const mutedRef = useRef(false);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [handoffStatus, setHandoffStatus] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const micStreamRef = useRef<MediaStream | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef<number | null>(null);
  const silenceTimerRef = useRef<number | null>(null);
  const finalBufferRef = useRef<string>("");
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioQueueRef = useRef<Array<{ b64: string; mime: string }>>([]);
  const abortControllerRef = useRef<AbortController | null>(null);
  const turnSeqRef = useRef(0);
  const msgSeqRef = useRef(0);
  const endRef = useRef<HTMLDivElement | null>(null);

  const nextId = (prefix: string) => {
    msgSeqRef.current += 1;
    return `${prefix}-${msgSeqRef.current}`;
  };

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [conversation, voiceState]);

  const stopPlayback = useCallback(() => {
    audioQueueRef.current = [];
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
  }, []);

  const stopMicrophone = useCallback(() => {
    if (silenceTimerRef.current !== null) {
      window.clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = null;
    }
    if (rafRef.current !== null) {
      window.cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    if (recognitionRef.current) {
      try {
        recognitionRef.current.abort();
      } catch {
        // ignore
      }
      recognitionRef.current = null;
    }
    if (micStreamRef.current) {
      micStreamRef.current.getTracks().forEach((t) => t.stop());
      micStreamRef.current = null;
    }
    if (audioCtxRef.current) {
      void audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    finalBufferRef.current = "";
    setInterimTranscript("");
    setMicLevel(0);
  }, []);

  useEffect(() => {
    return () => {
      turnSeqRef.current += 1;
      abortControllerRef.current?.abort();
      stopPlayback();
      stopMicrophone();
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [stopPlayback, stopMicrophone]);

  const speakTextFallback = useCallback(
    (text: string, expectedTurnSeq: number) => {
      if (mutedRef.current || typeof window === "undefined" || !("speechSynthesis" in window)) {
        setVoiceState("Ready");
        return;
      }
      const chunks = splitSentencesForSpeech(text);
      if (chunks.length === 0) {
        setVoiceState("Ready");
        return;
      }
      let rate = 1.0;
      let pitch = 1.0;
      try {
        const raw = window.localStorage.getItem("awy_voice_settings");
        if (raw) {
          const parsed = JSON.parse(raw);
          if (typeof parsed.speechRate === "number") rate = parsed.speechRate;
          if (typeof parsed.speechPitch === "number") pitch = parsed.speechPitch;
        }
      } catch {
        // ignore
      }
      window.speechSynthesis.cancel();
      let idx = 0;
      const speakNext = () => {
        if (turnSeqRef.current !== expectedTurnSeq || mutedRef.current || idx >= chunks.length) {
          setVoiceState("Ready");
          return;
        }
        const utt = new SpeechSynthesisUtterance(chunks[idx]);
        idx += 1;
        utt.lang = language === "ml" ? "ml-IN" : "en-IN";
        utt.rate = rate;
        utt.pitch = pitch;
        utt.onstart = () => {
          if (turnSeqRef.current === expectedTurnSeq) setVoiceState("Speaking");
        };
        utt.onend = () => {
          speakNext();
        };
        utt.onerror = () => {
          setVoiceState("Ready");
        };
        window.speechSynthesis.speak(utt);
      };
      speakNext();
    },
    [language]
  );

  const playNextRef = useRef<((expectedTurnSeq: number, fallbackText?: string) => void) | null>(null);

  const playNextQueuedAudio = useCallback(
    (expectedTurnSeq: number, fallbackText?: string) => {
      if (turnSeqRef.current !== expectedTurnSeq || mutedRef.current) {
        audioQueueRef.current = [];
        setVoiceState("Ready");
        return;
      }
      const next = audioQueueRef.current.shift();
      if (!next) {
        audioRef.current = null;
        setVoiceState("Ready");
        return;
      }
      const audio = new Audio(`data:${next.mime};base64,${next.b64}`);
      audioRef.current = audio;
      audio.onplay = () => {
        if (turnSeqRef.current === expectedTurnSeq) setVoiceState("Speaking");
      };
      audio.onended = () => {
        audioRef.current = null;
        playNextRef.current?.(expectedTurnSeq, fallbackText);
      };
      audio.onerror = () => {
        audioRef.current = null;
        if (fallbackText) {
          speakTextFallback(fallbackText, expectedTurnSeq);
        } else {
          setVoiceState("Ready");
        }
      };
      void audio.play().catch(() => {
        audioRef.current = null;
        if (fallbackText) {
          speakTextFallback(fallbackText, expectedTurnSeq);
        } else {
          setVoiceState("Ready");
        }
      });
    },
    [speakTextFallback]
  );

  useEffect(() => {
    playNextRef.current = playNextQueuedAudio;
  }, [playNextQueuedAudio]);

  const playAudioIfAvailable = useCallback(
    (
      audioB64?: string | null,
      provider?: string,
      mimeType?: string | null,
      responseText?: string,
      expectedTurnSeq: number = turnSeqRef.current
    ) => {
      if (mutedRef.current || turnSeqRef.current !== expectedTurnSeq) {
        setVoiceState("Ready");
        return;
      }
      if (!audioB64 || provider === "unconfigured" || provider === "elevenlabs_error") {
        if (responseText) {
          speakTextFallback(responseText, expectedTurnSeq);
        } else {
          setVoiceState("Ready");
        }
        return;
      }
      stopPlayback();
      const resolvedMime =
        mimeType ||
        (audioB64.startsWith("SUQz") ||
        audioB64.startsWith("//") ||
        audioB64.startsWith("/+") ||
        audioB64.startsWith("/w") ||
        audioB64.startsWith("/z")
          ? "audio/mpeg"
          : "audio/wav");
      audioQueueRef.current.push({ b64: audioB64, mime: resolvedMime });
      playNextQueuedAudio(expectedTurnSeq, responseText);
    },
    [playNextQueuedAudio, speakTextFallback, stopPlayback]
  );

  const sendQuery = useCallback(
    async (rawText: string) => {
      const trimmed = rawText.trim();
      if (!trimmed) return;

      turnSeqRef.current += 1;
      const myTurnSeq = turnSeqRef.current;
      abortControllerRef.current?.abort();
      const controller = new AbortController();
      abortControllerRef.current = controller;
      const timeoutId = window.setTimeout(() => controller.abort(), 25000);

      stopPlayback();
      setVoiceError(null);
      setInputText("");
      setInterimTranscript("");
      onAppendTurn({
        id: nextId("u"),
        sender: "user",
        text: trimmed,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      });

      const lower = trimmed.toLowerCase();
      if (lower.includes("emi") || lower.includes("loan") || lower.includes("finance")) {
        setVoiceState("Calculating");
      } else if (lower.includes("test drive") || lower.includes("appointment")) {
        setVoiceState("Awaiting confirmation");
      } else if (lower.includes("suv") || lower.includes("car") || lower.includes("bike") || lower.includes("under") || lower.includes("compare")) {
        setVoiceState("Searching vehicles");
      } else {
        setVoiceState("Processing");
      }

      try {
        const linkedCustomerId =
          typeof window !== "undefined" ? window.localStorage.getItem("awy_customer_id") : null;
        const res = await fetch(`${API_V1_BASE}/voice/text`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          signal: controller.signal,
          body: JSON.stringify({
            session_id: sessionId,
            text: trimmed,
            synthesize_audio: !mutedRef.current,
            language,
            customer_id: linkedCustomerId || null,
          }),
        });
        window.clearTimeout(timeoutId);
        if (turnSeqRef.current !== myTurnSeq) return;
        if (!res.ok) {
          throw new Error(`Request failed (${res.status})`);
        }
        const json = await res.json();
        if (turnSeqRef.current !== myTurnSeq) return;
        const data = json.data || {};
        const respText = data.response_text || "I have processed your automotive request.";

        onAppendTurn({
          id: nextId("a"),
          sender: "assistant",
          text: respText,
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
          vehicles: data.recommended_vehicles || [],
          intent: data.session_memory?.user_intent,
        });

        playAudioIfAvailable(
          data.audio_base64,
          data.audio_provider,
          data.audio_mime_type,
          respText,
          myTurnSeq
        );
      } catch (err) {
        window.clearTimeout(timeoutId);
        if (err instanceof DOMException && err.name === "AbortError") {
          if (turnSeqRef.current === myTurnSeq) {
            setVoiceState("Error");
            setVoiceError("Request timed out. Please check your connection and try again.");
          }
          return;
        }
        if (turnSeqRef.current !== myTurnSeq) return;
        setVoiceState("Error");
        setVoiceError("Unable to reach the AWY assistant backend. Please ensure the API server is running.");
        onAppendTurn({
          id: nextId("a"),
          sender: "assistant",
          text: "The AWY backend is currently unreachable. Please check your connection and try again.",
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        });
      }
    },
    [language, onAppendTurn, playAudioIfAvailable, sessionId, stopPlayback]
  );

  useEffect(() => {
    if (!externalPrompt) return;
    const timer = window.setTimeout(() => {
      void sendQuery(externalPrompt);
      onClearExternalPrompt();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [externalPrompt, onClearExternalPrompt, sendQuery]);

  const startVoiceCapture = async () => {
    setVoiceError(null);
    turnSeqRef.current += 1;
    abortControllerRef.current?.abort();
    stopPlayback();
    stopMicrophone();

    if (typeof window === "undefined") return;
    const SpeechRec =
      (window as unknown as { SpeechRecognition?: new () => SpeechRecognitionLike }).SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => SpeechRecognitionLike }).webkitSpeechRecognition;

    if (!SpeechRec) {
      setVoiceError("Browser speech recognition is unavailable on this device. Please type your query below.");
      setVoiceState("Ready");
      return;
    }

    try {
      setVoiceState("Connecting");
      if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        micStreamRef.current = stream;
        try {
          const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
          if (AudioCtx) {
            const ctx = new AudioCtx();
            audioCtxRef.current = ctx;
            const source = ctx.createMediaStreamSource(stream);
            const analyser = ctx.createAnalyser();
            analyser.fftSize = 256;
            source.connect(analyser);
            const dataArr = new Uint8Array(analyser.frequencyBinCount);
            const tick = () => {
              if (!micStreamRef.current) return;
              analyser.getByteTimeDomainData(dataArr);
              let sum = 0;
              for (let i = 0; i < dataArr.length; i += 1) {
                const v = (dataArr[i] - 128) / 128;
                sum += v * v;
              }
              setMicLevel(Math.min(1, Math.sqrt(sum / dataArr.length) * 4));
              rafRef.current = window.requestAnimationFrame(tick);
            };
            rafRef.current = window.requestAnimationFrame(tick);
          }
        } catch {
          // AudioContext meter is optional
        }
      }

      // Open live WebSocket session if not already open for state synchronization
      if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
        try {
          const ws = new WebSocket(`${getWebSocketOrigin()}/api/v1/voice/stream/${sessionId}`);
          wsRef.current = ws;
          ws.onerror = () => {
            wsRef.current = null;
          };
        } catch {
          // Typed HTTP endpoint remains available
        }
      }

      const recognition = new SpeechRec();
      recognition.lang = language === "ml" ? "ml-IN" : "en-IN";
      recognition.interimResults = true;
      recognition.continuous = true;

      const submitBufferedTranscript = () => {
        if (silenceTimerRef.current !== null) {
          window.clearTimeout(silenceTimerRef.current);
          silenceTimerRef.current = null;
        }
        const combined = finalBufferRef.current.trim();
        stopMicrophone();
        if (combined) {
          void sendQuery(combined);
        } else {
          setVoiceState("Ready");
        }
      };

      recognition.onstart = () => {
        setVoiceState("Listening");
      };
      recognition.onresult = (event) => {
        let interim = "";
        const startIdx = event.resultIndex ?? 0;
        for (let i = startIdx; i < event.results.length; i += 1) {
          const res = event.results[i];
          const txt = res?.[0]?.transcript || "";
          if (res?.isFinal) {
            finalBufferRef.current = `${finalBufferRef.current} ${txt}`.trim();
          } else {
            interim += txt;
          }
        }
        setInterimTranscript(`${finalBufferRef.current} ${interim}`.trim());
        // Allow natural pauses (~1.4s) before finalizing the voice turn
        if (silenceTimerRef.current !== null) {
          window.clearTimeout(silenceTimerRef.current);
        }
        silenceTimerRef.current = window.setTimeout(submitBufferedTranscript, 1400);
      };
      recognition.onerror = (ev) => {
        stopMicrophone();
        if (ev?.error === "not-allowed" || ev?.error === "service-not-allowed") {
          setVoiceError("Microphone permission denied. Allow microphone access or type your message.");
          setVoiceState("Error");
        } else if (ev?.error === "no-speech") {
          setVoiceError("No speech detected. Try speaking again or type your query.");
          setVoiceState("Ready");
        } else if (ev?.error !== "aborted") {
          setVoiceError("Voice recognition interrupted. You can retry or use text input.");
          setVoiceState("Ready");
        }
      };
      recognition.onend = () => {
        const pending = finalBufferRef.current.trim();
        if (pending && silenceTimerRef.current !== null) {
          submitBufferedTranscript();
        } else {
          stopMicrophone();
          setVoiceState((prev) => (prev === "Listening" ? "Ready" : prev));
        }
      };

      recognitionRef.current = recognition;
      recognition.start();
    } catch {
      stopMicrophone();
      setVoiceError("Microphone permission is required for voice input. Use text input anytime.");
      setVoiceState("Error");
    }
  };

  const handleInterruptOrStop = () => {
    turnSeqRef.current += 1;
    abortControllerRef.current?.abort();
    stopPlayback();
    stopMicrophone();
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "interrupt" }));
    }
    setVoiceState("Interrupted");
    window.setTimeout(() => setVoiceState("Ready"), 300);
  };

  const handleFeedback = async (turn: ConversationTurn, rating: "positive" | "negative") => {
    onRateTurn(turn.id, rating);
    try {
      await fetch(`${API_V1_BASE}/operations/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_id: sessionId,
          query: conversation[Math.max(0, conversation.indexOf(turn) - 1)]?.text || turn.text,
          response_text: turn.text,
          rating,
          category: "accuracy",
          language,
        }),
      });
    } catch {
      // ignore non-blocking feedback error
    }
  };

  const handleRequestHumanAdvisor = async () => {
    setHandoffStatus("Submitting advisor handoff request...");
    try {
      const res = await fetch(`${API_V1_BASE}/agents/turn`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          conversation_id: sessionId,
          user_input: "I want to talk to a human dealership advisor.",
          language,
          dealership_id: "apex-kerala-01",
        }),
      });
      const json = await res.json();
      setHandoffStatus(json.data?.response_text || "Escalated to dealership advisor.");
    } catch {
      setHandoffStatus("Unable to reach dealership escalation service right now.");
    }
  };

  const stateBadgeStyle: Record<VoiceLifecycleState, string> = {
    Ready: "bg-slate-100 text-slate-700",
    Connecting: "bg-amber-50 text-amber-700",
    Listening: "bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200",
    Processing: "bg-blue-50 text-blue-700",
    "Searching vehicles": "bg-blue-50 text-blue-700",
    Calculating: "bg-blue-50 text-blue-700",
    "Awaiting confirmation": "bg-amber-50 text-amber-700",
    Speaking: "bg-emerald-50 text-emerald-700",
    Interrupted: "bg-slate-100 text-slate-600",
    Error: "bg-red-50 text-red-700",
  };

  return (
    <div className="mx-auto flex h-full max-w-5xl flex-col px-4 py-6 sm:px-6 lg:px-8">
      {/* Primary Automotive Consultation Header */}
      <div className="flex flex-col justify-between gap-4 border-b border-slate-200 pb-5 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            {language === "ml"
              ? "ഇന്ന് നിങ്ങളുടെ വാഹന യാത്രയിൽ AWY എങ്ങനെ സഹായിക്കാം?"
              : "How can AWY help with your automotive journey today?"}
          </h1>
          <p className="mt-1.5 text-sm text-slate-600">
            {language === "ml"
              ? "വാഹന തിരയൽ, താരതമ്യം, EMI, ടെസ്റ്റ് ഡ്രൈവ്, സർവീസ് ഷെഡ്യൂൾ, വാറന്റി, പരാതി പരിഹാരം എന്നിവയ്ക്കായി ചോദിക്കൂ."
              : "With you, beyond the purchase — vehicle advocacy, verified comparisons, finance, service schedules, warranty, and support."}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-semibold ${stateBadgeStyle[voiceState]}`}
            aria-live="polite"
          >
            {voiceState}
          </span>
          <button
            type="button"
            onClick={() => {
              mutedRef.current = !isMuted;
              setIsMuted(mutedRef.current);
              if (mutedRef.current) {
                stopPlayback();
                if (voiceState === "Speaking") setVoiceState("Ready");
              }
            }}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
          >
            {isMuted ? "Unmute Audio" : "Mute Audio"}
          </button>
          <button
            type="button"
            onClick={onOpenVoiceSettings}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
          >
            Voice Config
          </button>
          {conversation.length > 0 && (
            <button
              type="button"
              onClick={onClearConversation}
              className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
            >
              New Session
            </button>
          )}
        </div>
      </div>

      {voiceError && (
        <div role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs text-red-700">
          {voiceError}
        </div>
      )}

      {handoffStatus && (
        <div className="mt-4 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-xs text-indigo-800">
          {handoffStatus}
        </div>
      )}

      {/* Conversation Area / Suggested Automotive Queries */}
      <div className="mt-5 flex-1 space-y-5 overflow-y-auto pb-6">
        {conversation.length === 0 ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-6">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Suggested Automotive Queries
            </h2>
            <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
              {SUGGESTED_QUERIES.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => void sendQuery(q)}
                  className="rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-3 text-left text-xs font-medium text-slate-800 hover:border-indigo-300 hover:bg-indigo-50/50 transition"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            {conversation.map((turn) => (
              <div
                key={turn.id}
                className={`flex flex-col ${turn.sender === "user" ? "items-end" : "items-start"}`}
              >
                <div
                  className={`max-w-3xl rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    turn.sender === "user"
                      ? "bg-indigo-600 text-white"
                      : "border border-slate-200 bg-white text-slate-800"
                  }`}
                >
                  <p>{turn.text}</p>
                  <div className="mt-1.5 flex items-center justify-between gap-4 text-[11px] opacity-75">
                    <span>{turn.timestamp}</span>
                    {turn.sender === "assistant" && (
                      <span className="flex items-center space-x-2">
                        <button
                          type="button"
                          onClick={() => void handleFeedback(turn, "positive")}
                          className={`rounded px-1.5 py-0.5 ${
                            turn.feedbackRating === "positive" ? "bg-emerald-100 text-emerald-700 font-semibold" : "hover:bg-slate-100"
                          }`}
                        >
                          Helpful
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleFeedback(turn, "negative")}
                          className={`rounded px-1.5 py-0.5 ${
                            turn.feedbackRating === "negative" ? "bg-red-100 text-red-700 font-semibold" : "hover:bg-slate-100"
                          }`}
                        >
                          Needs Review
                        </button>
                      </span>
                    )}
                  </div>
                </div>

                {/* Inline Dynamic Automotive Result Cards */}
                {turn.sender === "assistant" && turn.vehicles && turn.vehicles.length > 0 && (
                  <div className="mt-3 w-full">
                    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
                      {turn.vehicles.map((v) => {
                        const isSaved = favourites.includes(v.id);
                        return (
                          <div key={v.id} className="space-y-1.5">
                            <VehicleCard
                              vehicle={v}
                              language={language}
                              isComparing={comparingVehicles.some((c) => c.id === v.id)}
                              onToggleCompare={onToggleCompare}
                              onAction={(action, veh) => {
                                if (action === "details") onSelectVehicleForDetails(veh);
                                if (action === "finance") onSelectVehicleForEMI(veh);
                                if (action === "test_drive") onSelectVehicleForTestDrive(veh);
                              }}
                            />
                            <button
                              type="button"
                              onClick={() => onToggleFavourite(v)}
                              className="w-full rounded-lg border border-slate-200 bg-white py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-50"
                            >
                              {isSaved ? "Saved ✓" : "Save Vehicle"}
                            </button>
                          </div>
                        );
                      })}
                    </div>
                    {turn.vehicles.length >= 2 && (
                      <div className="mt-2 flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() => {
                            turn.vehicles?.slice(0, 2).forEach((v) => {
                              if (!comparingVehicles.some((c) => c.id === v.id)) {
                                onToggleCompare(v);
                              }
                            });
                            onOpenCompare();
                          }}
                          className="rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                        >
                          Open Side-by-Side Comparison
                        </button>
                      </div>
                    )}
                  </div>
                )}
              </div>
            ))}
            <div ref={endRef} />
          </div>
        )}
      </div>

      {/* Unified Voice + Text Input Bar */}
      <div className="sticky bottom-0 border-t border-slate-200 bg-white pt-3 pb-2">
        {interimTranscript && (
          <div className="mb-2 flex items-center justify-between rounded-xl border border-indigo-100 bg-indigo-50/70 px-3 py-1.5 text-xs text-indigo-800">
            <span className="truncate">Listening: &ldquo;{interimTranscript}&rdquo;</span>
            <span className="ml-2 inline-block h-2 w-12 overflow-hidden rounded-full bg-indigo-200">
              <span
                className="block h-full bg-indigo-600 transition-all duration-75"
                style={{ width: `${Math.round(micLevel * 100)}%` }}
              />
            </span>
          </div>
        )}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void sendQuery(inputText);
          }}
          className="flex flex-wrap items-center gap-2 rounded-2xl border border-slate-300 bg-white p-2 focus-within:border-indigo-500"
        >
          <select
            aria-label="Conversation Language"
            value={language}
            onChange={(e) => setLanguage(e.target.value as "en" | "ml")}
            className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-xs font-semibold text-slate-700"
          >
            <option value="en">EN</option>
            <option value="ml">മലയാളം</option>
          </select>

          <input
            type="text"
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            placeholder={
              language === "ml"
                ? "വാഹനങ്ങൾ, വില, EMI അല്ലെങ്കിൽ ടെസ്റ്റ് ഡ്രൈവ് ചോദിക്കൂ..."
                : "Ask about SUVs, motorcycles, on-road pricing, EMI, or a test drive..."
            }
            className="min-w-[180px] flex-1 px-2 py-2 text-sm text-slate-900 placeholder-slate-400 focus:outline-hidden"
          />

          {voiceState === "Connecting" ||
          voiceState === "Listening" ||
          voiceState === "Processing" ||
          voiceState === "Searching vehicles" ||
          voiceState === "Calculating" ||
          voiceState === "Awaiting confirmation" ||
          voiceState === "Speaking" ? (
            <button
              type="button"
              onClick={handleInterruptOrStop}
              className="rounded-xl bg-red-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-red-700"
            >
              Stop
            </button>
          ) : (
            <button
              type="button"
              onClick={() => void startVoiceCapture()}
              aria-label="Speak to AWY"
              className="inline-flex items-center space-x-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold text-slate-700 hover:border-indigo-300 hover:text-indigo-700"
            >
              <VoiceIcon className="h-4 w-4" />
              <span>Voice</span>
            </button>
          )}

          <button
            type="submit"
            disabled={!inputText.trim() || voiceState === "Processing" || voiceState === "Searching vehicles"}
            className="inline-flex items-center space-x-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <span>Send</span>
            <SendIcon className="h-3.5 w-3.5" />
          </button>
        </form>

        <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
          <span>
            Grounded in verified catalog records • Saved vehicles: {favourites.length}
          </span>
          <button
            type="button"
            onClick={() => void handleRequestHumanAdvisor()}
            className="font-semibold text-indigo-700 hover:underline"
          >
            Talk to Dealership Advisor
          </button>
        </div>
      </div>
    </div>
  );
};
