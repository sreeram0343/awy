/**
 * Self-echo suppression for live voice calls.
 * Protects against microphone feedback loops when speaker audio leaks back into
 * SpeechRecognition (including slightly garbled ASR transcriptions or reverb tails)
 * while still allowing genuine user barge-in such as "15 lakh" or "compare them".
 */

export const ECHO_COOLDOWN_MS = 750;
export const STALE_ECHO_WINDOW_MS = 1800;

export interface EchoCheckOptions {
  isPlaying: boolean;
  msSincePlaybackEnded: number;
}

const STOP_WORDS = new Set(["a", "an", "the", "is", "are", "to", "of", "in", "on", "for", "and", "or"]);

export function normalizeForEcho(text: string): string {
  return text
    .toLowerCase()
    .replace(/₹/g, " rupees ")
    .replace(/\brs\.?\b/g, " rupees ")
    .replace(/\binr\b/g, " rupees ")
    .replace(/[^\p{L}\p{N}\s]+/gu, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function tokenize(normalized: string): string[] {
  if (!normalized) return [];
  return normalized.split(" ").filter(Boolean);
}

function contentOverlapRatio(heardTokens: string[], spokenSet: Set<string>): number {
  if (!heardTokens.length || !spokenSet.size) return 0;
  let hits = 0;
  for (const token of heardTokens) {
    if (spokenSet.has(token)) {
      hits += 1;
      continue;
    }
    // Catch minor ASR corruptions like "exter" -> "extra" or "rupee" -> "rupees"
    if (token.length >= 4) {
      for (const candidate of spokenSet) {
        if (candidate.length >= 4 && (candidate.startsWith(token.slice(0, 4)) || token.startsWith(candidate.slice(0, 4)))) {
          hits += 1;
          break;
        }
      }
    }
  }
  return hits / heardTokens.length;
}

/**
 * Returns true when a mic transcript looks like AWY hearing its own TTS output.
 */
export function isLikelySelfEcho(
  transcript: string,
  recentAssistantTexts: string[],
  options: EchoCheckOptions
): boolean {
  const normHeard = normalizeForEcho(transcript);
  if (!normHeard) return true;
  if (!recentAssistantTexts.length) return false;

  const inActiveEchoWindow = options.isPlaying || options.msSincePlaybackEnded < ECHO_COOLDOWN_MS;
  const inStaleWindow = options.msSincePlaybackEnded < STALE_ECHO_WINDOW_MS;

  if (!inActiveEchoWindow && !inStaleWindow) return false;

  if (inActiveEchoWindow && normHeard.length < 2) return true;

  const heardTokens = tokenize(normHeard);
  const meaningfulHeard = heardTokens.filter((t) => !STOP_WORDS.has(t));

  for (const rawSpoken of recentAssistantTexts) {
    const normSpoken = normalizeForEcho(rawSpoken);
    if (!normSpoken) continue;

    // 1. Exact or substring match against assistant speech
    if (inActiveEchoWindow && normHeard.length >= 3 && normSpoken.includes(normHeard)) {
      return true;
    }
    if (inStaleWindow && normHeard.length >= 8 && normSpoken.includes(normHeard)) {
      return true;
    }

    // 2. Fuzzy token-overlap check (catches slightly mis-transcribed speaker feedback)
    const spokenSet = new Set(tokenize(normSpoken));
    const ratioAll = contentOverlapRatio(heardTokens, spokenSet);
    const ratioMeaningful = meaningfulHeard.length
      ? contentOverlapRatio(meaningfulHeard, spokenSet)
      : ratioAll;

    if (inActiveEchoWindow) {
      if (heardTokens.length >= 2 && (ratioAll >= 0.6 || ratioMeaningful >= 0.65)) {
        return true;
      }
      if (heardTokens.length >= 4 && (ratioAll >= 0.5 || ratioMeaningful >= 0.5)) {
        return true;
      }
    } else if (inStaleWindow) {
      if (heardTokens.length >= 4 && ratioAll >= 0.75) {
        return true;
      }
    }
  }

  return false;
}
