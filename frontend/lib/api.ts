// Public values are embedded by Next.js at build time.
const configuredUrl =
  process.env.NEXT_PUBLIC_API_URL?.trim() ||
  process.env.NEXT_PUBLIC_API_BASE_URL?.trim();

export const API_ORIGIN = configuredUrl
  ? configuredUrl.replace(/(?:\/api\/v1)?\/*$/, "")
  : process.env.NODE_ENV === "development"
    ? "http://localhost:8000"
    : "";

export const API_V1_BASE = `${API_ORIGIN}/api/v1`;

export function getWebSocketOrigin(): string {
  if (API_ORIGIN.startsWith("https://")) {
    return API_ORIGIN.replace(/^https:\/\//, "wss://");
  }
  if (API_ORIGIN.startsWith("http://")) {
    return API_ORIGIN.replace(/^http:\/\//, "ws://");
  }
  if (typeof window !== "undefined") {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    return `${proto}//${window.location.host}`;
  }
  return "ws://localhost:8000";
}
