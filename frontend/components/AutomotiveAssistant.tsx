"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Orbit from "./Orbit";
import { CallAudio } from "../lib/voiceAudio";
import { BuyerShortlist, type CarOption } from "./BuyerShortlist";
import { isLikelySelfEcho } from "../lib/echoGuard";
import { API_V1_BASE, getWebSocketOrigin } from "../lib/api";
import { SendIcon, VoiceIcon } from "./AwyIcons";
import { LiveCallAgentPanel } from "./LiveCallAgentPanel";
import {
  DiscoveryRequirements,
  ExecutedToolSummary,
  LiveRecommendationPanel,
} from "./LiveRecommendationPanel";

export type VoiceLifecycleState =
  | "Ready"
  | "Connecting"
  | "Listening"
  | "Processing"
  | "Speaking"
  | "Interrupted"
  | "Error";

export interface WebSearchSource {
  title: string;
  snippet: string;
  url: string;
  source_name: string;
}

export interface ConversationTurn {
  shortlist?: CarOption[];
  id: string;
  sender: "user" | "assistant";
  text: string;
  timestamp: string;
  intent?: string;
  feedbackRating?: "positive" | "negative";
  webSearchSources?: WebSearchSource[];
  webSearchError?: string;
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
  onOpenVoiceSettings: () => void;
  onSwitchTab?: (tab: "history" | "finance" | "test_drives" | "ownership_support") => void;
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
  onOpenVoiceSettings,
  onSwitchTab,
}) => {
  const [inputText, setInputText] = useState("");
  const [interimTranscript, setInterimTranscript] = useState("");

  const [voiceState, setVoiceState] = useState<VoiceLifecycleState>("Ready");
  const [isMuted, setIsMuted] = useState(false);
  const mutedRef = useRef(false);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const reportAudioFailure = (code?: string, detail?: string) => {
    if (code === "quota_exceeded") {
      mutedRef.current = true;
      setIsMuted(true);
      setVoiceError("ElevenLabs has insufficient voice credits. Keep speaking or typing for text replies. Unmute after credits renew.");
    } else {
      setVoiceError(detail || "ElevenLabs audio is currently unavailable. Response shown as text.");
    }
  };
  const [handoffStatus, setHandoffStatus] = useState<string | null>(null);
  const [webSearchEnabled, setWebSearchEnabled] = useState(false);
  const [showInsightsMobile, setShowInsightsMobile] = useState(false);

  const [liveRequirements, setLiveRequirements] = useState<DiscoveryRequirements>({});
  const [liveIntent, setLiveIntent] = useState<string | null>(null);
  const [liveActiveAgent, setLiveActiveAgent] = useState<string | null>(null);
  const [lastTool, setLastTool] = useState<ExecutedToolSummary | null>(null);
  const [latestWebSources, setLatestWebSources] = useState<WebSearchSource[]>([]);
  const [latestWebError, setLatestWebError] = useState<string | null>(null);

  const abortControllerRef = useRef<AbortController | null>(null);
  const turnSeqRef = useRef(0);
  const msgSeqRef = useRef(0);
  const endRef = useRef<HTMLDivElement | null>(null);

  const nextId = (prefix: string) => {
    msgSeqRef.current += 1;
    return `${prefix}-${Date.now()}-${msgSeqRef.current}`;
  };

  useEffect(() => {
    const latest = endRef.current?.previousElementSibling;
    if (!latest) return;
    const reveal = () => latest.scrollIntoView({ block: "start", behavior: "instant" });
    reveal();
    window.addEventListener("resize", reveal);
    return () => window.removeEventListener("resize", reveal);
  }, [conversation]);

  const [inCall, setInCall] = useState(false);
  const call = useRef<{
    close: () => void;
    submit: (text: string) => void;
    silence: () => void;
    interrupt: () => void;
    getLevel: () => number;
  } | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const stopPlayback = useCallback(() => {
    audioRef.current?.pause();
    audioRef.current = null;
    call.current?.silence();
  }, []);

  const cleanup = useCallback(() => {
    turnSeqRef.current++;
    abortControllerRef.current?.abort();
    call.current?.close();
    call.current = null;
    stopPlayback();
  }, [stopPlayback]);

  useEffect(() => () => cleanup(), [cleanup, sessionId]);

  const callStart = useRef(0);
  const [summary, setSummary] = useState<{duration:number; turns:ConversationTurn[]} | null>(null);
  const highlights = summary?.turns.filter(t => t.sender === "user").map(t => t.text) ?? [];
  const lastAnswer = summary?.turns.slice().reverse().find(t => t.sender === "assistant");
  const lastCars = summary?.turns.slice().reverse().find(t => t.shortlist?.length)?.shortlist;
  const hangUp = (duration: number) => {
    setSummary({duration, turns:conversation.slice(callStart.current)});
    handleInterruptOrStop();
  };

  const handleInterruptOrStop = () => {
    cleanup();
    setInCall(false);
    setInterimTranscript("");
    setVoiceState("Ready");
  };

  const startVoiceCapture = () => {
    if (call.current) return;
    const browser = window as Window & {
      SpeechRecognition?: new () => SpeechRecognitionLike;
      webkitSpeechRecognition?: new () => SpeechRecognitionLike;
    };
    const Recognition = browser.SpeechRecognition || browser.webkitSpeechRecognition;
    if (!window.AudioContext) {
      setVoiceError("Live calls require a browser with Web Audio support.");
      return;
    }
    const mic = Recognition ? new Recognition() : null;
    const player = new CallAudio();
    let micStream: MediaStream | null = null;
    let releaseCapture: (() => void) | undefined;
    let transcription: AbortController | undefined;
    let pendingSource: "voice" | "typed" = "typed";
    let socket: WebSocket;
    let closed = false, busy = false, micDisabled = !mic;
    let retries = 0, micRetries = 0, turn = 0;
    let reconnectTimer = 0, restartTimer = 0, pauseTimer = 0;
    let final = "", pending = "";
    const recentSpoken: string[] = [];
    let lastPlaybackEndedAt = 0;
    const rememberSpoken = (text: string) => {
      const cleaned = text.trim();
      if (!cleaned) return;
      recentSpoken.push(cleaned);
      if (recentSpoken.length > 3) recentSpoken.shift();
    };
    const msSincePlayback = () =>
      lastPlaybackEndedAt > 0 ? Math.max(0, performance.now() - lastPlaybackEndedAt) : Number.POSITIVE_INFINITY;
    const fail = (message: string) => {
      if (closed) return;
      handleInterruptOrStop();
      setVoiceError(message);
    };
    const append = (sender: ConversationTurn["sender"], text: string, shortlist?: CarOption[]) =>
      onAppendTurn({ id: nextId(sender), sender, text, shortlist, timestamp: new Date().toLocaleTimeString([], {hour:"2-digit", minute:"2-digit"}) });
    let welcomeTimer = 0;
    let heardBuyer = false;
    const welcome = () => {
      if (closed || turn || heardBuyer || pending || !releaseCapture || mutedRef.current ||
          socket.readyState !== WebSocket.OPEN) return;
      busy = true;
      socket.send(JSON.stringify({type:"call_start", language, turn_id: ++turn}));
    };

    const interrupt = () => {
      if (transcription) setVoiceState("Listening");
      transcription?.abort();
      transcription = undefined;
      if (!busy && !player.playing) return;
      turn++;
      busy = false;
      const wasPlaying = player.playing;
      player.stop();
      if (wasPlaying) lastPlaybackEndedAt = performance.now();
      if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({type:"interrupt"}));
      setVoiceState("Listening");
    };
    const submit = (text: string, source: "voice" | "typed" = "typed") => {
      if (closed || !text.trim()) return;
      transcription?.abort();
      transcription = undefined;
      clearTimeout(pauseTimer);
      final = "";
      setInterimTranscript("");
      if (socket.readyState !== WebSocket.OPEN) {
        pending = (pending + " " + text).trim();
        pendingSource = source;
        return;
      }
      interrupt();
      player.stop();
      busy = true;
      setVoiceError(null);
      setVoiceState("Processing");
      append("user", text);
      socket.send(JSON.stringify({ type:"text_input", source, turn_id: ++turn, text, language,
        format:"pcm_24000", muted:mutedRef.current, web_search: webSearchEnabled,
        customer_id:localStorage.getItem("awy_customer_id") }));
    };

    const connect = () => {
      socket = new WebSocket(`${getWebSocketOrigin()}/api/v1/voice/stream/${encodeURIComponent(sessionId)}`);
      socket.onopen = () => {
        if (closed) return;
        setVoiceState("Listening");
        if (releaseCapture) welcomeTimer = window.setTimeout(welcome, 450);
        if (pending) {
          submit(pending, pendingSource);
          pending = "";
        }
      };
      socket.onmessage = ({data}) => {
        if (closed) return;
        const event = JSON.parse(data);
        if (event.turn_id !== undefined && event.turn_id !== turn) return;
        if (event.type === "welcome") {
          rememberSpoken(event.text);
        } else if (event.type === "agent_transcript") {
          retries = 0;
          rememberSpoken(String(event.text || ""));
          append("assistant", event.text, event.shortlist);
        } else if (event.type === "echo_suppressed") {
          busy = false;
          if (!player.playing) setVoiceState("Listening");
        } else if (event.type === "tool_executed" && event.tool) {
          setLastTool(event.tool as ExecutedToolSummary);
        } else if (event.type === "memory_updated" && event.memory) {
          const mem = event.memory;
          if (mem.user_intent) setLiveIntent(String(mem.user_intent));
          if (mem.active_agent) setLiveActiveAgent(String(mem.active_agent));
          if (mem.customer_requirements && typeof mem.customer_requirements === "object") {
            setLiveRequirements(mem.customer_requirements as DiscoveryRequirements);
          }
          if (Array.isArray(mem.web_search_results) && mem.web_search_results.length > 0) {
            setLatestWebSources(mem.web_search_results as WebSearchSource[]);
          }
          setLatestWebError(mem.web_search_error ? String(mem.web_search_error) : null);
        } else if (event.type === "audio_chunk" && !mutedRef.current) {
          if (event.provider !== "elevenlabs" || event.mime_type !== "audio/pcm" || event.sample_rate !== 24000) {
            fail("Unexpected audio provider or format.");
            return;
          }
          try {
            setVoiceState("Speaking");
            player.enqueue(event.data, () => {
              lastPlaybackEndedAt = performance.now();
              if (!busy) setVoiceState("Listening");
            });
          } catch (error) { fail(String(error)); }
        } else if (event.type === "audio_unavailable") {
          busy = false;
          if (!mutedRef.current) {
            reportAudioFailure(event.code, event.error_detail);
          }
          if (!player.playing) setVoiceState("Listening");
        } else if (event.type === "error") {
          setVoiceError(event.message);
          busy = false;
          if (!player.playing) setVoiceState("Listening");
        } else if (event.state === "listening" && event.turn_id === turn) {
          busy = false;
          if (!player.playing) setVoiceState("Listening");
        }
      };
      socket.onclose = () => {
        if (closed) return;
        if (busy) setVoiceError("Connection lost during your answer. Please repeat it once reconnected.");
        busy = false;
        turn++;
        player.stop();
        if (++retries > 4) return fail("Could not reconnect to AWY.");
        setVoiceState("Connecting");
        reconnectTimer = window.setTimeout(connect, 250 * 2 ** (retries - 1));
      };
    };

    if (mic) {
      mic.continuous = true;
      mic.interimResults = true;
      mic.lang = language === "ml" ? "ml-IN" : "en-IN";
      mic.onresult = (event) => {
        if (closed) return;
        micRetries = 0;
        let interim = "";
        let acceptedAny = false;
        const echoOpts = {
          isPlaying: player.playing,
          msSincePlaybackEnded: msSincePlayback(),
        };
        for (let i = event.resultIndex ?? 0; i < event.results.length; i++) {
          const result = event.results[i];
          const text = result[0].transcript.trim();
          if (!text || isLikelySelfEcho(text, recentSpoken, echoOpts)) {
            continue;
          }
          acceptedAny = true;
          interrupt();
          if (result.isFinal) final = (final + " " + text).trim();
          else interim += text;
        }
        if (!acceptedAny) return;
        setInterimTranscript((final + " " + interim).trim());
        clearTimeout(pauseTimer);
        if (final) {
          const delay = interim ? 1500 : /(?:\d|\b(?:and|or|about|around|under|of))$/i.test(final) ? 650 : 350;
          pauseTimer = window.setTimeout(() => submit(final, "voice"), delay);
        }
      };
      mic.onerror = ({error}) => {
        if (error === "no-speech") return;
        if (error === "network" && ++micRetries < 4) return;
        if (error === "network" || error === "service-not-allowed") {
          micDisabled = true;
          setVoiceError("Browser speech-to-text unavailable (" + error + "). Type below while AWY speaks live.");
          return;
        }
        fail("Speech recognition: " + (error || "unknown error"));
      };
      mic.onend = () => {
        if (!closed && !micDisabled) restartTimer = window.setTimeout(startMic, 150 * 2 ** micRetries);
      };
      mic.onstart = () => {};
    }
    const startMic = () => {
      if (!closed && mic && !micDisabled) {
        try { mic.start(); } catch (error) { fail(String(error)); }
      }
    };
    const transcribe = async (wav: string) => {
      if (closed || !wav) return;
      const controller = new AbortController();
      transcription = controller;
      setVoiceState("Processing");
      const timeout = window.setTimeout(() => controller.abort(), 20000);
      try {
        const requestTranscript = () => fetch(`${API_V1_BASE}/voice/transcribe`, {
          method: "POST", signal: controller.signal,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ audio_base64: wav, mime_type: "audio/wav", language }),
        });
        let response = await requestTranscript();
        if (response.status === 504 && !closed && transcription === controller && !controller.signal.aborted) {
          response = await requestTranscript();
        }
        if (closed || transcription !== controller) return;
        if (response.status === 503 && mic && !micDisabled) {
          releaseCapture?.();
          releaseCapture = undefined;
          setVoiceState("Listening");
          setVoiceError("Switching to browser speech recognition. Please repeat your question.");
          startMic();
          return;
        }
        if (!response.ok) throw new Error("Transcription unavailable");
        const text = (await response.json()).data?.transcript?.trim();
        if (closed || transcription !== controller || controller.signal.aborted) return;
        if (text && !isLikelySelfEcho(text, recentSpoken, {
          isPlaying: player.playing, msSincePlaybackEnded: msSincePlayback(),
        })) submit(text, "voice");
        else setVoiceState("Listening");
      } catch {
        if (closed || transcription !== controller) return;
        setVoiceState("Listening");
        setVoiceError("Couldn't transcribe your speech. Please repeat or type below.");
      } finally {
        clearTimeout(timeout);
        if (transcription === controller) transcription = undefined;
      }
    };
    const startCapture = async () => {
      if (!navigator.mediaDevices?.getUserMedia) {
        if (mic) startMic();
        else setVoiceError("Microphone unavailable. Type below while AWY speaks live.");
        return;
      }
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
          },
        });
        if (closed) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }
        micStream = stream;
        releaseCapture = await player.capture(stream, () => {
          if (closed) return;
          heardBuyer = true;
          interrupt();
          setVoiceState("Listening");
        }, transcribe);
        if (closed) releaseCapture();
        else if (socket.readyState === WebSocket.OPEN) welcomeTimer = window.setTimeout(welcome, 450);
      } catch (err) {
        if (closed) return;
        const name = err instanceof DOMException ? err.name : "";
        if (name === "NotAllowedError" || name === "PermissionDeniedError") {
          micDisabled = true;
          setVoiceError("Microphone permission denied. Allow mic access or type below while AWY speaks live.");
        } else if (mic) {
          startMic();
        } else {
          setVoiceError("Microphone unavailable. Type below while AWY speaks live.");
        }
      }
    };
    call.current = {
      submit,
      interrupt,
      getLevel: () => player.getLevel(),
      silence: () => {
        const wasPlaying = player.playing;
        player.stop();
        if (wasPlaying) lastPlaybackEndedAt = performance.now();
        final = "";
        clearTimeout(pauseTimer);
        setInterimTranscript("");
        if (!busy) setVoiceState("Listening");
      },
      close: () => {
        closed = true;
        clearTimeout(welcomeTimer);
        transcription?.abort();
        releaseCapture?.();
        clearTimeout(reconnectTimer);
        clearTimeout(restartTimer);
        clearTimeout(pauseTimer);
        mic?.abort();
        micStream?.getTracks().forEach((track) => track.stop());
        micStream = null;
        socket?.close();
        player.close();
      }
    };
    setVoiceError(null);
    setVoiceState("Connecting");
    setSummary(null);
    callStart.current = conversation.length;
    setInCall(true);
    void player.resume().catch(error => fail(String(error)));
    connect();
    void startCapture();
  };

  const sendQuery = useCallback(
    async (rawText: string) => {
      const trimmed = rawText.trim();
      if (!trimmed) return;
      if (call.current) {
        call.current.submit(trimmed);
        setInputText("");
        return;
      }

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

      setVoiceState("Processing");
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
            web_search: webSearchEnabled,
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
          shortlist: data.session_memory?.shortlist,
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
          intent: data.session_memory?.user_intent,
          webSearchSources: Array.isArray(data.session_memory?.web_search_results)
            ? data.session_memory.web_search_results
            : undefined,
          webSearchError: data.session_memory?.web_search_error || undefined,
        });

        if (data.tool_executed) {
          setLastTool(data.tool_executed as ExecutedToolSummary);
        }
        if (data.session_memory) {
          if (data.session_memory.user_intent) setLiveIntent(String(data.session_memory.user_intent));
          if (data.session_memory.active_agent) setLiveActiveAgent(String(data.session_memory.active_agent));
          if (
            data.session_memory.customer_requirements &&
            typeof data.session_memory.customer_requirements === "object"
          ) {
            setLiveRequirements(data.session_memory.customer_requirements as DiscoveryRequirements);
          }
          if (
            Array.isArray(data.session_memory.web_search_results) &&
            data.session_memory.web_search_results.length > 0
          ) {
            setLatestWebSources(data.session_memory.web_search_results as WebSearchSource[]);
          }
          setLatestWebError(data.session_memory.web_search_error || null);
        }

        if (mutedRef.current) {
          setVoiceState("Ready");
          return;
        }
        if (!data.audio_base64 || data.audio_provider !== "elevenlabs") {
          reportAudioFailure(data.provider_status, data.error_detail);
          setVoiceState("Ready");
          return;
        }
        const audio = new Audio("data:audio/mpeg;base64," + data.audio_base64);
        audioRef.current = audio;
        audio.onended = () => { if (audioRef.current === audio) setVoiceState("Ready"); };
        setVoiceState("Speaking");
        try { await audio.play(); } catch (error) {
          if (audioRef.current === audio) {
            setVoiceError(String(error));
            setVoiceState("Ready");
          }
        }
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
    [language, onAppendTurn, sessionId, stopPlayback, webSearchEnabled]
  );

  useEffect(() => {
    if (!externalPrompt) return;
    const timer = window.setTimeout(() => {
      void sendQuery(externalPrompt);
      onClearExternalPrompt();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [externalPrompt, onClearExternalPrompt, sendQuery]);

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
    const userMsg = "I want to talk to a human dealership advisor.";
    onAppendTurn({
      id: nextId("u"),
      sender: "user",
      text: userMsg,
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    });
    try {
      const linkedCustomerId =
        typeof window !== "undefined" ? window.localStorage.getItem("awy_customer_id") : null;
      const res = await fetch(`${API_V1_BASE}/agents/turn`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          conversation_id: sessionId,
          user_input: userMsg,
          language,
          dealership_id: "apex-kerala-01",
          customer_id: linkedCustomerId || null,
        }),
      });
      const json = await res.json();
      const replyText = json.data?.response_text || "Escalated to dealership advisor.";
      setHandoffStatus(replyText);
      onAppendTurn({
        id: nextId("a"),
        sender: "assistant",
        text: replyText,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        intent: json.data?.intent,
      });
    } catch {
      setHandoffStatus("Unable to reach dealership escalation service right now.");
    }
  };

  const stateBadgeStyle: Record<VoiceLifecycleState, string> = {
    Ready: "bg-slate-100 text-slate-700",
    Connecting: "bg-amber-50 text-amber-700",
    Listening: "bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200",
    Processing: "bg-blue-50 text-blue-700",
    Speaking: "bg-emerald-50 text-emerald-700",
    Interrupted: "bg-slate-100 text-slate-600",
    Error: "bg-red-50 text-red-700",
  };

  return (
    <div className="studio mx-auto flex h-full min-h-0 w-full max-w-6xl flex-col px-3 pt-3 sm:px-5">
      {/* Primary Automotive Consultation Header */}
      <div className="flex shrink-0 items-center justify-between gap-2 border-b border-slate-200 pb-2">
        <div>
          <h1 className="text-base font-bold text-slate-900 sm:text-xl">
            {language === "ml" ? "വാഹന സഹായം" : "Voice assistant"}
          </h1>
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
                if (!inCall && voiceState === "Speaking") setVoiceState("Ready");
              }
            }}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
          >
            {isMuted ? "Unmute Audio" : "Mute Audio"}
          </button>
          <button
            type="button"
            disabled={inCall} onClick={onOpenVoiceSettings}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
          >
            Voice settings
          </button>
          {conversation.length > 0 && (
            <button
              type="button"
              onClick={() => {
                handleInterruptOrStop();
                setLiveRequirements({});
                setLiveIntent(null);
                setLiveActiveAgent(null);
                setLastTool(null);
                setLatestWebSources([]);
                setLatestWebError(null);
                onClearConversation();
              }}
              className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 transition-smooth hover:bg-slate-50"
            >
              New Session
            </button>
          )}
          <button
            type="button"
            onClick={() => setShowInsightsMobile((prev) => !prev)}
            className="rounded-lg border border-indigo-200 bg-indigo-50/70 px-2.5 py-1 text-xs font-semibold text-indigo-700 transition-smooth hover:bg-indigo-100 lg:hidden"
          >
            {showInsightsMobile ? "Hide Live Insights" : "Live Insights"}
          </button>
        </div>
      </div>

      {handoffStatus && (
        <div className="mt-4 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-xs text-indigo-800 animate-awy-fade">
          {handoffStatus}
        </div>
      )}

      <div className="session-grid mt-3 grid min-h-0 flex-1 grid-cols-1 grid-rows-[minmax(0,1fr)] gap-6 overflow-hidden lg:grid-cols-12">
        <div className={`min-h-0 overflow-y-auto pb-3 lg:col-span-8 ${showInsightsMobile ? "hidden lg:block" : ""}`}>
        {conversation.length === 0 ? (
          <div className="call-stage">
            <Orbit state={voiceState} level={() => call.current?.getLevel() ?? 0}/>
            <h2>{language === "ml" ? "എങ്ങനെ സഹായിക്കാം?" : inCall ? (voiceState === "Processing" ? "Thinking…" : voiceState === "Speaking" ? "AWY is speaking" : voiceState === "Connecting" ? "Connecting…" : "Go ahead, I’m here.") : "What’s on your mind?"}</h2>
            {!inCall && <button className="solid-pill" aria-label="Speak to AWY" type="button" onClick={() => void startVoiceCapture()}>
              <VoiceIcon />{language === "ml" ? "സംസാരിക്കാം" : "Start a voice call"}
            </button>}
            {!inCall && <div className="sample-prompts">
              {(language === "ml" ? ["15 ലക്ഷത്തിൽ താഴെയുള്ള മികച്ച ഫാമിലി കാർ ഏതാണ്?", "എന്റെ വാഹനം എപ്പോഴാണ് സർവീസ് ചെയ്യേണ്ടത്?"] :
                ["Petrol automatic sedan under ₹15 lakh", "Compare Tata Nexon vs Hyundai Creta"]).map(prompt =>
                <button type="button" key={prompt} onClick={() => void sendQuery(prompt)}>{prompt}</button>)}
            </div>}
          </div>
        ) : (
          <div className="space-y-4 thread">
            {conversation.map((turn) => (
              <div
                key={turn.id}
                className={`flex flex-col animate-awy-enter ${turn.sender === "user" ? "items-end" : "items-start"}`}
              >
                <div
                  className={`max-w-3xl rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    turn.sender === "user"
                      ? "bg-indigo-600 text-white"
                      : "border border-slate-200 bg-white text-slate-800"
                  }`}
                >
                  <p className="whitespace-pre-line">{turn.text}</p>
                  {turn.sender === "assistant" && !!turn.shortlist?.length && (
                    <BuyerShortlist cars={turn.shortlist}
                      ask={turn === conversation[conversation.length - 1] ? prompt => void sendQuery(prompt) : undefined} />
                  )}
                  {turn.sender === "assistant" && turn.webSearchSources && turn.webSearchSources.length > 0 && (
                    <div className="mt-3 border-t border-slate-100 pt-2.5">
                      <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        {language === "ml" ? "വെബ് ഉറവിടങ്ങൾ" : "Web Sources"}
                      </p>
                      <div className="grid gap-1.5 sm:grid-cols-2">
                        {turn.webSearchSources.map((src, idx) => (
                          <a
                            key={`${turn.id}-src-${idx}`}
                            href={src.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="group flex flex-col rounded-lg border border-slate-200 bg-slate-50/70 p-2 text-left transition-colors hover:border-indigo-300 hover:bg-indigo-50/40"
                          >
                            <div className="flex items-center justify-between gap-1.5">
                              <span className="truncate text-[11px] font-semibold text-indigo-700 group-hover:underline">
                                [{idx + 1}] {src.title}
                              </span>
                              <span className="shrink-0 rounded bg-white px-1.5 py-0.5 text-[10px] font-medium text-slate-500 ring-1 ring-slate-200">
                                {src.source_name}
                              </span>
                            </div>
                            <p className="mt-1 line-clamp-2 text-[11px] text-slate-600">{src.snippet}</p>
                          </a>
                        ))}
                      </div>
                    </div>
                  )}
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

              </div>
            ))}
            <div ref={endRef} />
          </div>
        )}
        </div>

        <div
          className={`overflow-y-auto pb-6 lg:col-span-4 lg:block ${
            showInsightsMobile ? "block" : "hidden"
          }`}
        >
          <LiveRecommendationPanel
            language={language}
            requirements={liveRequirements}
            intent={liveIntent}
            activeAgent={liveActiveAgent}
            lastTool={lastTool}
            webSearchSources={latestWebSources}
            webSearchError={latestWebError}
            onQuickPrompt={(prompt) => void sendQuery(prompt)}
            onSwitchWorkspaceTab={onSwitchTab}
          />
        </div>
      </div>

      {summary && <dialog aria-label="Call summary" className="recap" ref={node => { if (node && !node.open) node.showModal(); }}
        onCancel={() => setSummary(null)}>
        <div className="kicker"><i/>Call ended · {Math.floor(summary.duration / 60)}m {summary.duration % 60}s</div>
        <h2>Call summary</h2>
        <p>{highlights.length} {highlights.length === 1 ? "message" : "messages"} · {language === "ml" ? "മലയാളം" : "English"}</p>
        {highlights.length > 0 && <p className="mt-4 text-sm">You said “{highlights.slice(-3).join(" · ")}”</p>}
        {lastCars && <h3 className="mt-5 font-medium">
          {lastCars.map(c => c.name + " " + c.variant).join(" · ")}
        </h3>}
        <p className="my-5">{lastAnswer?.text || "No completed answers in this call."}</p>
        <div className="flex flex-wrap items-center gap-4">
          <button autoFocus type="button" className="solid-pill" onClick={() => setSummary(null)}>Done</button>
          <button type="button" onClick={() => {setSummary(null);onSwitchTab?.("history");}}>View history ↗</button>
        </div>
      </dialog>}
      {/* Unified Voice + Text Input Bar */}
      <div className="composer relative z-20 shrink-0 border-t border-slate-200 bg-white pt-2 pb-2">
      <LiveCallAgentPanel compact={conversation.length === 0} key={String(inCall)}
        inCall={inCall}
        voiceState={voiceState}
        language={language}
        isMuted={isMuted}
        interimTranscript={interimTranscript}
        getOutputLevel={() => call.current?.getLevel() ?? 0}
        onToggleMute={() => {
          mutedRef.current = !isMuted;
          setIsMuted(mutedRef.current);
          if (mutedRef.current) stopPlayback();
        }}
        onInterrupt={() => call.current?.interrupt()}
        onEndCall={hangUp}
      />

      {voiceError && (
        <div role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs text-red-700 animate-awy-fade">
          {voiceError}
        </div>
      )}


        {interimTranscript && (
          <div className="mb-2 flex items-center justify-between rounded-xl border border-indigo-100 bg-indigo-50/70 px-3 py-1.5 text-xs text-indigo-800">
            <span className="truncate">Listening: &ldquo;{interimTranscript}&rdquo;</span>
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
            disabled={inCall} aria-label="Conversation Language"
            value={language}
            onChange={(e) => setLanguage(e.target.value as "en" | "ml")}
            className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-xs font-semibold text-slate-700"
          >
            <option value="en">EN</option>
            <option value="ml">മലയാളം</option>
          </select>

          <button
            type="button"
            onClick={() => setWebSearchEnabled((prev) => !prev)}
            aria-pressed={webSearchEnabled}
            aria-label="Toggle Web Search"
            className={`inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-2 text-xs font-semibold transition-colors ${
              webSearchEnabled
                ? "border-indigo-300 bg-indigo-50 text-indigo-700"
                : "border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100"
            }`}
          >
            <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="12" cy="12" r="10" />
              <path d="M2 12h20" />
              <path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z" />
            </svg>
            <span>{language === "ml" ? "വെബ് തിരയൽ" : "Web Search"}</span>
          </button>

          <input
            type="text"
            aria-label="Message AWY"
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            placeholder={
              language === "ml"
                ? "വാഹനങ്ങൾ, വില, EMI അല്ലെങ്കിൽ ടെസ്റ്റ് ഡ്രൈവ് ചോദിക്കൂ..."
                : "Tell me about your travel needs or budget..."
            }
            className="min-w-[180px] flex-1 px-2 py-2 text-sm text-slate-900 placeholder-slate-400 focus:outline-hidden"
          />

          {inCall ? null : voiceState === "Connecting" ||
          voiceState === "Listening" ||
          voiceState === "Processing" ||
          voiceState === "Speaking" ? (
            <button
              type="button"
              onClick={handleInterruptOrStop}
              className="rounded-xl bg-red-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-red-700"
            >
              Stop
            </button>
          ) : conversation.length === 0 ? null : (
            <button
              type="button"
              onClick={() => void startVoiceCapture()}
              aria-label="Speak to AWY"
              className="order-first inline-flex items-center gap-2 rounded-full bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700"
            >
              <VoiceIcon className="h-4 w-4" />
              <span>{language === "ml" ? "സംസാരിക്കാം" : "Talk to AWY"}</span>
            </button>
          )}

          <button
            type="submit"
            disabled={!inputText.trim() || voiceState === "Processing"}
            className="inline-flex items-center space-x-1.5 rounded-xl bg-slate-100 px-4 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-200 disabled:opacity-50"
          >
            <span>Send</span>
            <SendIcon className="h-3.5 w-3.5" />
          </button>
        </form>

        <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
          <span>
            {language === "ml" ? "കോളിൽ നിങ്ങളുടെ ശബ്ദം ജെമിനി എഴുത്താക്കി മാറ്റുന്നു." : "Live calls send speech to Gemini for transcription."}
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
