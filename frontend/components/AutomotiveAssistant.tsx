"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { API_V1_BASE, getWebSocketOrigin } from "../lib/api";
import {
  MicMonitorHandle,
  VoiceConnectionState,
  VoiceRecorderHandle,
  getSelectedMicDeviceId,
  startVoiceRecorder,
  voiceAudioEngine,
} from "../lib/voiceAudio";
import { Vehicle, VehicleCard } from "./VehicleCard";
import { SendIcon, VoiceIcon } from "./AwyIcons";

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
<<<<<<< HEAD
  resultIndex?: number;
  results: SpeechRecognitionResultLike[];
=======
  results: ArrayLike<SpeechRecognitionResultLike>;
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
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

interface WsServerMessage {
  type: string;
  state?: string;
  text?: string;
  vehicles?: Vehicle[];
  tool?: { tool_name?: string; status?: string };
  memory?: { user_intent?: string; active_agent?: string };
  data?: string;
  mime_type?: string;
  provider?: string;
  provider_status?: string;
  error_detail?: string;
  message?: string;
  code?: string;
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
<<<<<<< HEAD
  const [inputText, setInputText] = useState("");
  const [interimTranscript, setInterimTranscript] = useState("");
  const [micLevel, setMicLevel] = useState(0);
  const [voiceState, setVoiceState] = useState<VoiceLifecycleState>("Ready");
=======
  const active = useRef(false);
  const generation = useRef(0);
  const resume = useRef<() => void>(() => {});
  const reply = useRef("");
  const playing = useRef(false);
  const pending = useRef(false);
  const [inputText, setInputText] = useState("");
  const [interimTranscript, setInterimTranscript] = useState("");
  const [voiceState, setVoiceState] = useState<VoiceConnectionState>("Disconnected");
  const [activityDetail, setActivityDetail] = useState<string | null>(null);
  const [micLevel, setMicLevel] = useState(0);
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
  const [isMuted, setIsMuted] = useState(false);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [providerNotice, setProviderNotice] = useState<string | null>(null);
  const [handoffStatus, setHandoffStatus] = useState<string | null>(null);

  const backendSessionIdRef = useRef<string | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
<<<<<<< HEAD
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
=======
  const micMonitorRef = useRef<MicMonitorHandle | null>(null);
  const recorderRef = useRef<VoiceRecorderHandle | null>(null);
  const [isRecordingClip, setIsRecordingClip] = useState(false);
  const isMutedRef = useRef(false);
  const languageRef = useRef(language);
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c

  const endRef = useRef<HTMLDivElement | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);


  const pendingWsMetaRef = useRef<{
    vehicles?: Vehicle[];
    intent?: string;
    lastAssistantTurnId?: string;
  }>({});

  useEffect(() => {
    isMutedRef.current = isMuted;
  }, [isMuted]);

  useEffect(() => {
    languageRef.current = language;
  }, [language]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [conversation, voiceState, interimTranscript]);

<<<<<<< HEAD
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
=======
  const nextId = (prefix: string) => prefix + "-" + crypto.randomUUID();

  const finishPlayback = useCallback(() => {
    pending.current = false;
    playing.current = false;
    setActivityDetail(null);
    if (active.current) resume.current();
    else setVoiceState("Disconnected");
  }, []);

  const stopMicrophoneCapture = useCallback(() => {
    if (recorderRef.current) {
      recorderRef.current.cancel();
      recorderRef.current = null;
    }
    setIsRecordingClip(false);
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
    if (recognitionRef.current) {
      try {
        const rec = recognitionRef.current;
        rec.onstart = rec.onresult = rec.onend = rec.onerror = null;
        rec.abort();
      } catch {
        // ignore
      }
      recognitionRef.current = null;
    }
<<<<<<< HEAD
    if (micStreamRef.current) {
      micStreamRef.current.getTracks().forEach((t) => t.stop());
      micStreamRef.current = null;
    }
    if (audioCtxRef.current) {
      void audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    finalBufferRef.current = "";
=======
    if (micMonitorRef.current) {
      micMonitorRef.current.stop();
      micMonitorRef.current = null;
    }
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
    setInterimTranscript("");
    setMicLevel(0);
  }, []);

  useEffect(() => {
    return () => {
<<<<<<< HEAD
      turnSeqRef.current += 1;
      abortControllerRef.current?.abort();
      stopPlayback();
      stopMicrophone();
=======
      active.current = false;
      generation.current++;

      if (reconnectTimerRef.current) {
        window.clearTimeout(reconnectTimerRef.current);
      }
      voiceAudioEngine.stopPlayback();
      stopMicrophoneCapture();
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [stopMicrophoneCapture]);

<<<<<<< HEAD
  const speakTextFallback = useCallback(
    (text: string, expectedTurnSeq: number) => {
      if (isMuted || typeof window === "undefined" || !("speechSynthesis" in window)) {
        setVoiceState("Ready");
        return;
      }
      const chunks = splitSentencesForSpeech(text);
      if (chunks.length === 0) {
        setVoiceState("Ready");
        return;
=======
  const speakResponseText = useCallback(
    async (
      text: string,
      audioB64?: string | null,
      provider?: string,
      contentType?: string,
      providerStatus?: string | null,
      errorDetail?: string | null
    ) => {
      const epoch = generation.current;
      if (isMutedRef.current || !text.trim()) {
        finishPlayback();
        return;
      }

      playing.current = true;
      stopMicrophoneCapture();

      if (audioB64 && provider === "elevenlabs") {
        setVoiceState("Speaking");
        setActivityDetail("ElevenLabs Custom Voice");
        const ok = await voiceAudioEngine.playBase64Audio(
          audioB64,
          contentType || "audio/mpeg",
          {
            onPlay: () => {
              if (generation.current === epoch) setVoiceState("Speaking");
            },
            onEnded: () => {
              if (generation.current !== epoch) return;
              setActivityDetail(null);
              finishPlayback();
            },
            onError: (reason) => {
              if (generation.current !== epoch) return;
              setProviderNotice(`ElevenLabs audio playback issue: ${reason}`);
              setActivityDetail(null);
              finishPlayback();
            },
          }
        );
        if (ok) return;
      }

      if (provider !== "muted") {
        const reason = errorDetail || `ElevenLabs TTS unavailable (${providerStatus || "unconfigured"})`;
        setProviderNotice(
          `${reason} Response displayed as text without substituting a fallback voice.`
        );
      }
      setActivityDetail(null);
      finishPlayback();
    },
    [finishPlayback, stopMicrophoneCapture]
  );

  const handleReplaySpeech = async (text: string) => {
    if (!text.trim()) return;
    const epoch = ++generation.current;
    voiceAudioEngine.unlockAudio();
    voiceAudioEngine.stopPlayback();
    setVoiceError(null);
    setProviderNotice(null);
    setVoiceState("Thinking");
    setActivityDetail("Synthesizing custom voice");
    try {
      const res = await fetch(`${API_V1_BASE}/voice/elevenlabs/tts`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      const json = await res.json();
      if (generation.current !== epoch) return;
      const d = json.data || {};
      await speakResponseText(
        text,
        d.audio_base64,
        d.provider,
        d.content_type,
        d.provider_status,
        d.error_detail
      );
    } catch {
      if (generation.current !== epoch) return;
      setVoiceState("Error");
      setActivityDetail(null);
      setProviderNotice("Unable to synthesize custom ElevenLabs voice right now.");
    }
  };

  const ensureBackendSessionId = useCallback(async (): Promise<string> => {
    if (backendSessionIdRef.current) return backendSessionIdRef.current;
    const saved = sessionStorage.getItem("awy_session");
    if (saved) return (backendSessionIdRef.current = saved);
    const epoch = generation.current;
    try {
      const res = await fetch(`${API_V1_BASE}/voice/session`, {
        signal: AbortSignal.timeout(6000),
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          language: languageRef.current,
          dealership_id: "apex-kerala-01",
        }),
      });
      if (res.ok) {
        const json = await res.json();
        const sid = json.data?.session_id;
        if (sid && epoch === generation.current) {
          sessionStorage.setItem("awy_session", sid);
          backendSessionIdRef.current = sid;
          return sid;
        }
      }
    } catch {
      // Let the caller present a retryable error.
    }
    throw new Error("Session unavailable");
  }, []);

  const handleWsServerMessage = useCallback(
    (msg: WsServerMessage) => {
      if (msg.type === "state_change") {
        const raw = msg.state || "";
        if (raw === "listening") {
          return; // Only recognition.onstart means the microphone is listening.
        } else if (raw === "processing") {
          setVoiceState("Thinking");
          setActivityDetail("Processing query");
        } else if (raw === "searching_vehicles") {
          setVoiceState("Thinking");
          setActivityDetail("Searching vehicles");
        } else if (raw === "calculating") {
          setVoiceState("Thinking");
          setActivityDetail("Calculating pricing & EMI");
        } else if (raw === "awaiting_confirmation") {
          setVoiceState("Thinking");
          setActivityDetail("Checking slot availability");
        } else if (raw === "speaking") {
          setVoiceState("Speaking");
        } else if (raw === "interrupted") {
          voiceAudioEngine.stopPlayback();
          setActivityDetail("Interrupted");
        } else if (raw === "ended") {
          setVoiceState("Disconnected");
          setActivityDetail(null);
        }
        return;
      }

      if (msg.type === "memory_updated" && msg.memory?.user_intent) {
        pendingWsMetaRef.current.intent = msg.memory.user_intent;
        return;
      }

      if (msg.type === "vehicle_cards" && Array.isArray(msg.vehicles)) {
        pendingWsMetaRef.current.vehicles = msg.vehicles;
        return;
      }

      if (msg.type === "agent_transcript" && msg.text) {
        reply.current = msg.text;
        const turnId = nextId("a");
        pendingWsMetaRef.current.lastAssistantTurnId = turnId;
        onAppendTurn({
          id: turnId,
          sender: "assistant",
          text: msg.text,
          timestamp: new Date().toISOString(),
          vehicles: pendingWsMetaRef.current.vehicles || [],
          intent: pendingWsMetaRef.current.intent,
        });
        pendingWsMetaRef.current = { lastAssistantTurnId: turnId };
        return;
      }

      if (msg.type === "audio_chunk" || msg.type === "audio_unavailable") {
        const text = reply.current;
        reply.current = "";
        if (text) void speakResponseText(text, msg.data, msg.provider, msg.mime_type, msg.provider_status, msg.error_detail);
        return;
      }

      if (msg.type === "error") {
        pending.current = false;
        reply.current = "";
        if (msg.code === "transcript_required") {
          setVoiceError("No speech recognized. Please speak clearly or type your question.");
          setVoiceState("Listening");
        } else {
          setVoiceError(msg.message || "Voice stream error occurred.");
          setVoiceState("Error");
        }
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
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
        if (turnSeqRef.current !== expectedTurnSeq || idx >= chunks.length) {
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
<<<<<<< HEAD
    [isMuted, language]
  );

  const playNextRef = useRef<((expectedTurnSeq: number, fallbackText?: string) => void) | null>(null);

  const playNextQueuedAudio = useCallback(
    (expectedTurnSeq: number, fallbackText?: string) => {
      if (turnSeqRef.current !== expectedTurnSeq || isMuted) {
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
    [isMuted, speakTextFallback]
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
      if (isMuted || turnSeqRef.current !== expectedTurnSeq) {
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
    [isMuted, playNextQueuedAudio, speakTextFallback, stopPlayback]
=======
    [onAppendTurn, speakResponseText]
  );

  const handleWsMessageRef = useRef(handleWsServerMessage);
  useEffect(() => {
    handleWsMessageRef.current = handleWsServerMessage;
  }, [handleWsServerMessage]);

  const connectWebSocket = async () => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;
    const epoch = generation.current;
    const sid = await ensureBackendSessionId();
    if (!active.current || epoch !== generation.current) return;
    await new Promise<void>((resolve) => {
      const ws = new WebSocket(`${getWebSocketOrigin()}/api/v1/voice/stream/${sid}`);
      wsRef.current = ws;
      const timer = window.setTimeout(() => { ws.close(); resolve(); }, 4500);
      const done = () => { window.clearTimeout(timer); resolve(); };
      ws.onopen = done;
      ws.onmessage = (evt) => {
        if (wsRef.current === ws) handleWsMessageRef.current(JSON.parse(evt.data));
      };
      ws.onclose = () => {
        done();
        if (wsRef.current !== ws) return;
        wsRef.current = null;
        setProviderNotice("Voice connection lost. Using HTTP until the next microphone start.");
        if (pending.current && !reply.current && !ws.bufferedAmount && !playing.current) {
          pending.current = false;
          setVoiceState("Error");
          setVoiceError("Connection lost. Check the result before retrying.");
        } else if (reply.current) {
          const text = reply.current;
          reply.current = "";
          void speakResponseText(text);
        }
      };
    });
  };

  const sendQueryHttpFallback = useCallback(
    async (trimmed: string) => {
      const epoch = generation.current;
      const lower = trimmed.toLowerCase();
      setVoiceState("Thinking");
      if (lower.includes("emi") || lower.includes("loan") || lower.includes("finance")) {
        setActivityDetail("Calculating");
      } else if (lower.includes("test drive") || lower.includes("appointment")) {
        setActivityDetail("Checking slots");
      } else if (
        lower.includes("suv") ||
        lower.includes("car") ||
        lower.includes("bike") ||
        lower.includes("under") ||
        lower.includes("compare")
      ) {
        setActivityDetail("Searching vehicles");
      } else {
        setActivityDetail("Consulting AWY");
      }

      const sid = await ensureBackendSessionId();
      const linkedCustomerId =
        typeof window !== "undefined" ? window.localStorage.getItem("awy_customer_id") : null;

      const res = await fetch(`${API_V1_BASE}/voice/text`, {
        signal: AbortSignal.timeout(35000),
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_id: sid,
          text: trimmed,
          synthesize_audio: !isMutedRef.current,
          language,
          customer_id: linkedCustomerId || null,
        }),
      });
      if (!res.ok) {
        throw new Error(`Request failed (${res.status})`);
      }
      const json = await res.json();
      if (generation.current !== epoch) return;
      const data = json.data || {};
      if (!data.response_text) throw new Error("Empty response");
      const replyText = data.response_text;

      onAppendTurn({
        id: nextId("a"),
        sender: "assistant",
        text: replyText,
        timestamp: new Date().toISOString(),
        vehicles: data.recommended_vehicles || [],
        intent: data.session_memory?.user_intent,
      });

      await speakResponseText(
        replyText,
        data.audio_base64,
        data.audio_provider,
        data.audio_content_type,
        data.provider_status,
        data.error_detail
      );
    },
    [ensureBackendSessionId, language, onAppendTurn, speakResponseText]
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
  );

  const sendQuery = useCallback(
    async (rawText: string, viaVoice = false) => {
      const trimmed = rawText.trim();
      if (!trimmed || pending.current) return;
      const epoch = generation.current;
      pending.current = true;
      stopMicrophoneCapture();
      voiceAudioEngine.stopPlayback();

<<<<<<< HEAD
      turnSeqRef.current += 1;
      const myTurnSeq = turnSeqRef.current;
      abortControllerRef.current?.abort();
      const controller = new AbortController();
      abortControllerRef.current = controller;
      const timeoutId = window.setTimeout(() => controller.abort(), 25000);

      stopPlayback();
=======
      voiceAudioEngine.unlockAudio();
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
      setVoiceError(null);
      setInputText("");
      setInterimTranscript("");
      onAppendTurn({
        id: nextId("u"),
        sender: "user",
        text: trimmed,
        timestamp: new Date().toISOString(),
      });

      const ws = wsRef.current;
      const linkedCustomerId =
        typeof window !== "undefined" ? window.localStorage.getItem("awy_customer_id") : null;

      if (ws && ws.readyState === WebSocket.OPEN) {
        setVoiceState("Thinking");
        ws.send(
          JSON.stringify(
            viaVoice
              ? {
                  type: "audio_chunk",
                  is_final: true,
                  transcript: trimmed,
                  synthesize_audio: !isMutedRef.current,
                  language,
                  customer_id: linkedCustomerId || null,
                }
              : {
                  type: "text_input",
                  text: trimmed,
                  synthesize_audio: !isMutedRef.current,
                  language,
                  customer_id: linkedCustomerId || null,
                }
          )
        );
        return;
      }

      try {
<<<<<<< HEAD
        const linkedCustomerId =
          typeof window !== "undefined" ? window.localStorage.getItem("awy_customer_id") : null;
        const res = await fetch(`${API_V1_BASE}/voice/text`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          signal: controller.signal,
          body: JSON.stringify({
            session_id: sessionId,
            text: trimmed,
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
=======
        await sendQueryHttpFallback(trimmed);
      } catch {
        if (epoch !== generation.current) return;
        pending.current = false;
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
        setVoiceState("Error");
        setActivityDetail(null);
        setVoiceError("Unable to reach the AWY assistant backend. Ensure port 8000 is running.");
        onAppendTurn({
          id: nextId("a"),
          sender: "assistant",
          text: "The AWY backend is currently unreachable. Please check your connection and try again.",
          timestamp: new Date().toISOString(),
        });
      }
    },
<<<<<<< HEAD
    [language, onAppendTurn, playAudioIfAvailable, sessionId, stopPlayback]
=======
    [language, onAppendTurn, sendQueryHttpFallback, stopMicrophoneCapture]
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
  );

  useEffect(() => {
    if (!externalPrompt) return;
    const timer = window.setTimeout(() => {
      void sendQuery(externalPrompt);
      onClearExternalPrompt();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [externalPrompt, onClearExternalPrompt, sendQuery]);

<<<<<<< HEAD
  const startVoiceCapture = async () => {
    setVoiceError(null);
    turnSeqRef.current += 1;
    abortControllerRef.current?.abort();
    stopPlayback();
    stopMicrophone();

    if (typeof window === "undefined") return;
=======
  const startBrowserSpeechFallbackCapture = (epoch: number) => {
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
    const SpeechRec =
      (window as unknown as { SpeechRecognition?: new () => SpeechRecognitionLike }).SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => SpeechRecognitionLike }).webkitSpeechRecognition;

    if (!SpeechRec) {
      stopMicrophoneCapture();
      setVoiceError("Audio recording and browser SpeechRecognition are unavailable. Use text input below.");
      setVoiceState("Disconnected");
      setActivityDetail(null);
      return;
    }

    const recognition = new SpeechRec();
    recognition.lang = languageRef.current === "ml" ? "ml-IN" : "en-IN";
    recognition.interimResults = true;
    recognition.continuous = false;
    let finalCaptured = false;

    recognition.onstart = () => {
      if (generation.current !== epoch) return;
      setVoiceState("Listening");
      setActivityDetail("Browser Speech Capture");
    };

    recognition.onresult = (event) => {
      if (generation.current !== epoch) return;
      let interim = "";
      let finalText = "";
      for (let i = 0; i < event.results.length; i++) {
        const resItem = event.results[i];
        const piece = resItem?.[0]?.transcript || "";
        if (resItem.isFinal) finalText += piece;
        else interim += piece;
      }
      setInterimTranscript(interim.trim());
      if (finalText.trim()) {
        finalCaptured = true;
        setInterimTranscript("");
        stopMicrophoneCapture();
        void sendQuery(finalText.trim(), true);
      }
    };

    recognition.onerror = (ev) => {
      stopMicrophoneCapture();
      if (ev?.error === "not-allowed" || ev?.error === "service-not-allowed") {
        setVoiceError("Microphone permission denied. Allow microphone access or type your message.");
        setVoiceState("Error");
      } else {
        setVoiceError(`Voice capture stopped (${ev?.error || "no-speech"}). Retry or use text input.`);
        finishPlayback();
      }
      setActivityDetail(null);
    };

    recognition.onend = () => {
      recognitionRef.current = null;
      if (!finalCaptured) {
        stopMicrophoneCapture();
        finishPlayback();
      }
    };

    recognitionRef.current = recognition;
    try {
<<<<<<< HEAD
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
=======
      recognition.start();
    } catch {
      stopMicrophoneCapture();
      setVoiceError("Could not start speech recognition. Click Voice again or use text input.");
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
      setVoiceState("Error");
    }
  };

<<<<<<< HEAD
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
=======
  const startVoiceCapture = async () => {
    const epoch = ++generation.current;
    active.current = true;
    voiceAudioEngine.unlockAudio();
    setVoiceError(null);
    setProviderNotice(null);
    voiceAudioEngine.stopPlayback();
    stopMicrophoneCapture();

    if (typeof window === "undefined") return;
    const selectedMic = getSelectedMicDeviceId();

    setVoiceState("Connecting");
    setActivityDetail("Connecting microphone");

    if (!navigator.mediaDevices?.getUserMedia) {
      setVoiceError("Microphone access is unavailable in this browser context. Use text input below.");
      setVoiceState("Error");
      setActivityDetail(null);
      return;
    }

    await connectWebSocket();
    if (epoch !== generation.current) return;

    // Single-stream native-rate MediaRecorder + Gemini transcription (respects selected mic deviceId without dual-capture clashes)
    if (typeof MediaRecorder !== "undefined") {
      try {
        const recorder = await startVoiceRecorder(selectedMic || undefined, {
          onLevel: (lvl) => {
            if (generation.current === epoch) setMicLevel(lvl);
          },
          onSpeechDetected: () => {
            if (generation.current === epoch) setActivityDetail("Recording speech");
          },
          onError: (msg) => {
            if (generation.current !== epoch) return;
            recorderRef.current = null;
            setIsRecordingClip(false);
            setVoiceError(msg);
            setVoiceState("Error");
            setActivityDetail(null);
          },
          onComplete: async (clip) => {
            if (generation.current !== epoch) return;
            recorderRef.current = null;
            setIsRecordingClip(false);
            setMicLevel(0);

            if (clip.peakLevel < 1) {
              setVoiceError("No speech detected on the selected microphone. Speak clearly or check Voice Config.");
              active.current = false;
              setActivityDetail(null);
              setVoiceState("Disconnected");
              return;
            }

            setVoiceState("Thinking");
            setActivityDetail("Transcribing speech");
            try {
              const res = await fetch(`${API_V1_BASE}/voice/transcribe`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                  audio_base64: clip.base64,
                  mime_type: clip.mimeType,
                  language: languageRef.current,
                }),
              });
              if (generation.current !== epoch) return;
              if (res.status === 503) {
                startBrowserSpeechFallbackCapture(epoch);
                return;
              }
              if (!res.ok) {
                throw new Error(`Transcription error (${res.status})`);
              }
              const json = await res.json();
              const transcript = String(json.data?.transcript || "").trim();
              if (!transcript) {
                setVoiceError("Could not detect clear words. Try speaking closer to the microphone or use text.");
                active.current = false;
                setActivityDetail(null);
                setVoiceState("Disconnected");
                return;
              }
              void sendQuery(transcript, true);
            } catch {
              if (generation.current !== epoch) return;
              setVoiceError("Speech transcription failed. Please retry or use text input.");
              active.current = false;
              setActivityDetail(null);
              setVoiceState("Error");
            }
          },
        });

        if (generation.current !== epoch) {
          recorder.cancel();
          return;
        }
        recorderRef.current = recorder;
        setIsRecordingClip(true);
        setVoiceState("Listening");
        setActivityDetail("Microphone ready — speak now");
        return;
      } catch {
        if (generation.current !== epoch) return;
        setVoiceError("Microphone permission denied or device unavailable. Check Voice Config.");
        setVoiceState("Error");
        setActivityDetail(null);
        return;
      }
    }

    startBrowserSpeechFallbackCapture(epoch);
  };

  useEffect(() => {
    resume.current = () => {
      if (reconnectTimerRef.current) window.clearTimeout(reconnectTimerRef.current);
      reconnectTimerRef.current = window.setTimeout(() => {
        if (active.current && !pending.current && !recognitionRef.current && !recorderRef.current) {
          void startVoiceCapture();
        }
      }, 300);
    };
  });

  const handleInterruptOrStop = () => {
    generation.current++;
    active.current = false;
    playing.current = false;
    pending.current = false;
    reply.current = "";
    pendingWsMetaRef.current = {};
    if (reconnectTimerRef.current) window.clearTimeout(reconnectTimerRef.current);
    voiceAudioEngine.stopPlayback();
    stopMicrophoneCapture();
    const ws = wsRef.current;
    wsRef.current = null;
    if (ws?.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: "interrupt" }));
    ws?.close();
    setActivityDetail(null);
    setVoiceState("Disconnected");
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
  };

  const handleFeedback = async (turn: ConversationTurn, rating: "positive" | "negative") => {
    try {
      const result = await fetch(`${API_V1_BASE}/operations/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_id: await ensureBackendSessionId(),
          query: conversation[Math.max(0, conversation.indexOf(turn) - 1)]?.text || turn.text,
          response_text: turn.text,
          rating,
          category: "accuracy",
          language,
        }),
      });
      if (!result.ok) throw new Error();
      onRateTurn(turn.id, rating);
    } catch {
      setVoiceError("Feedback was not saved. Please retry.");
    }
  };

  const handleRequestHumanAdvisor = async () => {
    setHandoffStatus("Submitting advisor handoff request...");
    try {
      const res = await fetch(`${API_V1_BASE}/agents/turn`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          conversation_id: await ensureBackendSessionId(),
          user_input: "I want to talk to a human dealership advisor",
          language,
        }),
      });
      const json = await res.json();
      if (!res.ok || !json.data?.response_text) throw new Error();
      setHandoffStatus(json.data.response_text);
    } catch {
      setHandoffStatus("Could not reach dealership handoff endpoint right now.");
    }
  };

  const stateBadgeStyle: Record<VoiceConnectionState, string> = {
    Disconnected: "bg-slate-100 text-slate-600",
    Connecting: "bg-amber-50 text-amber-700",
    Listening: "bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200",
    Thinking: "bg-blue-50 text-blue-700",
    Speaking: "bg-emerald-50 text-emerald-700",
    Error: "bg-red-50 text-red-700",
  };

  const isActiveVoice =
    voiceState === "Connecting" ||
    voiceState === "Listening" ||
    voiceState === "Speaking" ||
    voiceState === "Thinking";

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
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${stateBadgeStyle[voiceState]}`}
            aria-live="polite"
          >
            <span className="h-1.5 w-1.5 rounded-full bg-current" />
            {voiceState}
            {activityDetail ? ` • ${activityDetail}` : ""}
          </span>
          <button
            type="button"
            onClick={() => {
              setIsMuted((prev) => !prev);
              if (!isMuted && voiceState === "Speaking") {
                voiceAudioEngine.stopPlayback();
                finishPlayback();
              }
            }}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
          >
            {isMuted ? "Unmute Audio" : "Mute Audio"}
          </button>
          <button
            type="button"
            onClick={() => { handleInterruptOrStop(); onOpenVoiceSettings(); }}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
          >
            Voice Config
          </button>
          {conversation.length > 0 && (
            <button
              type="button"
              onClick={() => {
                handleInterruptOrStop();
                backendSessionIdRef.current = null;
                sessionStorage.removeItem("awy_session");
                onClearConversation();
              }}
              className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
            >
              New Session
            </button>
          )}
        </div>
      </div>

      {micLevel > 0 && (
        <div className="mt-3 rounded-xl border border-indigo-100 bg-indigo-50/60 px-4 py-2">
          <div className="flex items-center justify-between text-[11px] font-medium text-indigo-800">
            <span>{interimTranscript ? `Listening: "${interimTranscript}"` : "Listening to microphone..."}</span>
            <span>Mic input: {micLevel}%</span>
          </div>
          <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-indigo-100">
            <div
              className="h-full bg-indigo-600 transition-all duration-75"
              style={{ width: `${micLevel}%` }}
            />
          </div>
        </div>
      )}

      {providerNotice && (
        <div className="mt-3 flex items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-800">
          <span>{providerNotice}</span>
          <button
            type="button"
            onClick={() => setProviderNotice(null)}
            className="font-semibold text-amber-900 hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {voiceError && (
        <div role="alert" className="mt-3 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs text-red-700">
          {voiceError}
        </div>
      )}

      {handoffStatus && (
        <div className="mt-3 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-xs text-indigo-800">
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
                  className="rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-3 text-left text-xs font-medium text-slate-800 transition hover:border-indigo-300 hover:bg-indigo-50/50"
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
                      ? "bg-slate-900 text-white"
                      : "border border-slate-200 bg-white text-slate-800 shadow-2xs"
                  }`}
                >
                  <p className="whitespace-pre-line">{turn.text}</p>
                  <div
                    className={`mt-2 flex items-center justify-between gap-4 text-[11px] ${
                      turn.sender === "user" ? "text-slate-300" : "text-slate-400"
                    }`}
                  >
                    <span>
                      {Number.isNaN(Date.parse(turn.timestamp)) ? turn.timestamp : new Date(turn.timestamp).toLocaleTimeString()}
                      {turn.intent ? ` • ${turn.intent}` : ""}
                    </span>
                    {turn.sender === "assistant" && (
                      <span className="flex items-center space-x-2">
                        <button
                          type="button"
                          onClick={() => void handleReplaySpeech(turn.text)}
                          className="rounded px-1.5 py-0.5 text-slate-600 hover:bg-slate-100"
                        >
                          Replay Speech
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleFeedback(turn, "positive")}
                          className={`rounded px-1.5 py-0.5 ${
                            turn.feedbackRating === "positive"
                              ? "bg-emerald-50 font-semibold text-emerald-700"
                              : "hover:bg-slate-100"
                          }`}
                        >
                          Helpful
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleFeedback(turn, "negative")}
                          className={`rounded px-1.5 py-0.5 ${
                            turn.feedbackRating === "negative"
                              ? "bg-red-50 font-semibold text-red-700"
                              : "hover:bg-slate-100"
                          }`}
                        >
                          Needs Work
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

<<<<<<< HEAD
          {voiceState === "Connecting" ||
          voiceState === "Listening" ||
          voiceState === "Processing" ||
          voiceState === "Searching vehicles" ||
          voiceState === "Calculating" ||
          voiceState === "Awaiting confirmation" ||
          voiceState === "Speaking" ? (
=======
          {voiceState === "Speaking" && (
            <button type="button" onClick={() => { handleInterruptOrStop(); void startVoiceCapture(); }}>
              Interrupt
            </button>
          )}
          {isRecordingClip && (
            <button
              type="button"
              onClick={() => recorderRef.current?.stopAndSubmit()}
              className="rounded-xl bg-emerald-600 px-3 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
            >
              Send Speech
            </button>
          )}
          {isActiveVoice ? (
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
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
            disabled={!inputText.trim() || voiceState === "Thinking"}
            className="inline-flex items-center space-x-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <span>Send</span>
            <SendIcon className="h-3.5 w-3.5" />
          </button>
        </form>

        <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
          <span>Grounded in verified catalog records • Saved vehicles: {favourites.length}</span>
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
