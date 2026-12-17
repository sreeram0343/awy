"use client";

import React, { Suspense, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { API_V1_BASE } from "../../lib/api";
import { useAuth } from "../../components/AuthProvider";
import { AwyLogoMark, CheckIcon, GoogleLogo, ShieldIcon, VoiceIcon } from "../../components/AwyIcons";
import { FadeIn, SlideUp } from "../../components/MotionPrimitives";

declare global {
  interface Window {
    google?: {
      accounts: {
        id: {
          initialize: (cfg: {
            client_id: string;
            callback: (resp: { credential?: string }) => void;
            auto_select?: boolean;
          }) => void;
          renderButton: (
            el: HTMLElement,
            opts: Record<string, string | number | boolean>
          ) => void;
        };
        oauth2?: {
          initTokenClient: (cfg: {
            client_id: string;
            scope: string;
            callback: (resp: { access_token?: string; error?: string }) => void;
          }) => { requestAccessToken: () => void };
        };
      };
    };
  }
}

type LoginMode = "customer" | "staff";

function LoginContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const rawNext = searchParams.get("next");
  const nextPath = rawNext && rawNext.startsWith("/") && !rawNext.startsWith("//") ? rawNext : "/assistant";
  const initialMode: LoginMode = searchParams.get("mode") === "staff" ? "staff" : "customer";

  const {
    user,
    loading: authLoading,
    googleClientId,
    signInWithGoogleCredential,
    signInWithGoogleAccessToken,
    signOut,
  } = useAuth();

  const [mode, setMode] = useState<LoginMode>(initialMode);
  const [rememberMe, setRememberMe] = useState(true);
  const [gsiReady, setGsiReady] = useState(false);
  const [googleBusy, setGoogleBusy] = useState(false);
  const [customerError, setCustomerError] = useState<string | null>(null);
  const googleButtonRef = useRef<HTMLDivElement | null>(null);

  // Staff sign-in state
  const [staffToken, setStaffToken] = useState("");
  const [showStaffToken, setShowStaffToken] = useState(false);
  const [staffBusy, setStaffBusy] = useState(false);
  const [staffError, setStaffError] = useState<string | null>(null);

  useEffect(() => {
    if (!googleClientId || mode !== "customer" || user) return;

    const initGsi = () => {
      const g = window.google?.accounts?.id;
      if (!g) return;
      g.initialize({
        client_id: googleClientId,
        callback: (resp) => {
          if (!resp.credential) {
            setCustomerError("Google did not return an identity credential.");
            return;
          }
          setGoogleBusy(true);
          setCustomerError(null);
          void signInWithGoogleCredential(resp.credential, "en", rememberMe)
            .then(() => {
              router.push(nextPath);
            })
            .catch((err) => {
              setCustomerError(err instanceof Error ? err.message : "Google Sign-In failed.");
            })
            .finally(() => setGoogleBusy(false));
        },
      });
      if (googleButtonRef.current) {
        googleButtonRef.current.innerHTML = "";
        g.renderButton(googleButtonRef.current, {
          theme: "outline",
          size: "large",
          shape: "pill",
          text: "continue_with",
          width: 340,
        });
      }
      setGsiReady(true);
    };

    if (window.google?.accounts?.id) {
      initGsi();
      return;
    }

    const existing = document.querySelector<HTMLScriptElement>('script[data-awy-gsi="true"]');
    if (existing) {
      existing.addEventListener("load", initGsi);
      return () => existing.removeEventListener("load", initGsi);
    }

    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.dataset.awyGsi = "true";
    script.onload = initGsi;
    script.onerror = () => setCustomerError("Could not load Google Identity Services script.");
    document.head.appendChild(script);
  }, [googleClientId, mode, nextPath, rememberMe, router, signInWithGoogleCredential, user]);

  const handleGooglePopup = () => {
    setCustomerError(null);
    if (!googleClientId) {
      setCustomerError(
        "Google Sign-In requires GOOGLE_CLIENT_ID (or NEXT_PUBLIC_GOOGLE_CLIENT_ID) to be configured."
      );
      return;
    }
    const oauth2 = window.google?.accounts?.oauth2;
    if (!oauth2) {
      setCustomerError("Google Sign-In is still initializing. Please wait a moment and try again.");
      return;
    }
    setGoogleBusy(true);
    const client = oauth2.initTokenClient({
      client_id: googleClientId,
      scope: "openid email profile",
      callback: (resp) => {
        if (resp.error || !resp.access_token) {
          setGoogleBusy(false);
          setCustomerError(resp.error ? `Google sign-in cancelled (${resp.error}).` : "Missing Google token.");
          return;
        }
        void signInWithGoogleAccessToken(resp.access_token, "en", rememberMe)
          .then(() => {
            router.push(nextPath);
          })
          .catch((err) => {
            setCustomerError(err instanceof Error ? err.message : "Google Sign-In failed.");
          })
          .finally(() => setGoogleBusy(false));
      },
    });
    client.requestAccessToken();
  };

  const handleStaffSignIn = async (e: React.FormEvent) => {
    e.preventDefault();
    const candidate = staffToken.trim();
    if (!candidate) {
      setStaffError("Please enter your issued dealership staff credential.");
      return;
    }
    setStaffBusy(true);
    setStaffError(null);
    try {
      const res = await fetch(`${API_V1_BASE}/leads/access`, {
        headers: { Authorization: `Bearer ${candidate}` },
      });
      if (!res.ok) {
        throw new Error("Invalid or expired dealership staff credential.");
      }
      window.sessionStorage.setItem("awy_staff_token", candidate);
      router.push("/staff");
    } catch (err) {
      window.sessionStorage.removeItem("awy_staff_token");
      setStaffError(err instanceof Error ? err.message : "Unable to verify staff credential.");
    } finally {
      setStaffBusy(false);
    }
  };

  return (
    <div className="relative min-h-screen overflow-hidden bg-gradient-to-br from-slate-50 via-white to-indigo-50/50 text-slate-900">
      {/* Subtle animated ambient background elements */}
      <div aria-hidden="true" className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute -top-24 -right-24 h-80 w-80 rounded-full bg-indigo-200/30 blur-3xl animate-awy-float" />
        <div
          className="absolute -bottom-24 -left-24 h-80 w-80 rounded-full bg-blue-200/25 blur-3xl animate-awy-float"
          style={{ animationDelay: "3s" }}
        />
      </div>

      <header className="relative z-10 border-b border-slate-200/80 bg-white/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3.5 sm:px-8">
          <Link href="/" className="flex items-center gap-3 group">
            <AwyLogoMark size={32} />
            <div>
              <span className="block text-sm font-bold tracking-tight text-slate-900">AWY</span>
              <span className="block text-[11px] font-medium text-slate-500">Agent With You</span>
            </div>
          </Link>
          <div className="flex items-center gap-2.5 text-xs">
            <Link
              href="/assistant"
              className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 font-semibold text-slate-700 transition-smooth hover:bg-slate-50"
            >
              Browse as Guest
            </Link>
          </div>
        </div>
      </header>

      <main className="relative z-10 mx-auto grid max-w-6xl grid-cols-1 items-center gap-10 px-5 py-12 sm:px-8 lg:grid-cols-12 lg:py-20">
        {/* Left Value Summary */}
        <SlideUp className="space-y-6 lg:col-span-6">
          <span className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50/70 px-3.5 py-1 text-xs font-semibold text-indigo-700">
            <span className="h-1.5 w-1.5 rounded-full bg-indigo-600" />
            Verified Customer &amp; Dealership Access
          </span>

          <h1 className="text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">
            Continue your automotive journey with verified continuity.
          </h1>

          <p className="max-w-xl text-sm leading-relaxed text-slate-600 sm:text-base">
            Sign in with your Google account to sync vehicle discovery preferences, EMI plans,
            test-drive requests, and post-purchase ownership history across sessions—or continue as
            a guest anytime.
          </p>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white/90 p-4 shadow-2xs transition-smooth hover:border-indigo-200">
              <div className="flex items-center gap-2 text-indigo-700">
                <VoiceIcon className="h-4 w-4" />
                <span className="text-xs font-semibold">Live Voice Discovery</span>
              </div>
              <p className="mt-1.5 text-xs text-slate-600">
                Bilingual English &amp; Malayalam voice calls with real-time recommendations.
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white/90 p-4 shadow-2xs transition-smooth hover:border-indigo-200">
              <div className="flex items-center gap-2 text-emerald-700">
                <ShieldIcon className="h-4 w-4" />
                <span className="text-xs font-semibold">Consent-First Memory</span>
              </div>
              <p className="mt-1.5 text-xs text-slate-600">
                Export, edit, or delete saved preferences in one click under DPDP Act controls.
              </p>
            </div>
          </div>
        </SlideUp>

        {/* Right Sign-In Card */}
        <SlideUp delayMs={80} className="lg:col-span-6">
          <div className="mx-auto w-full max-w-md rounded-3xl border border-slate-200/90 bg-white p-6 shadow-xl shadow-slate-200/50 sm:p-8">
            {/* Mode Tabs */}
            <div
              role="tablist"
              aria-label="Account Type"
              className="grid grid-cols-2 rounded-2xl border border-slate-200 bg-slate-100/80 p-1"
            >
              <button
                type="button"
                role="tab"
                aria-selected={mode === "customer"}
                onClick={() => setMode("customer")}
                className={`rounded-xl py-2 text-xs font-semibold transition-smooth ${
                  mode === "customer"
                    ? "bg-white text-slate-900 shadow-xs"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Customer Sign In
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mode === "staff"}
                onClick={() => setMode("staff")}
                className={`rounded-xl py-2 text-xs font-semibold transition-smooth ${
                  mode === "staff"
                    ? "bg-white text-slate-900 shadow-xs"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Dealership Staff
              </button>
            </div>

            {mode === "customer" ? (
              <FadeIn className="mt-6 space-y-5">
                {authLoading ? (
                  <div className="space-y-3 py-6">
                    <div className="h-10 rounded-xl animate-awy-shimmer" />
                    <div className="h-10 rounded-xl animate-awy-shimmer" />
                  </div>
                ) : user ? (
                  <div className="space-y-4 rounded-2xl border border-emerald-200 bg-emerald-50/50 p-5">
                    <div className="flex items-center gap-3">
                      <div className="flex h-11 w-11 items-center justify-center rounded-full bg-indigo-600 text-sm font-bold text-white">
                        {user.name.slice(0, 1).toUpperCase()}
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-bold text-slate-900">{user.name}</p>
                        <p className="truncate text-xs text-slate-600">{user.email}</p>
                      </div>
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800">
                        <CheckIcon className="h-3 w-3" />
                        Verified
                      </span>
                    </div>

                    <div className="flex flex-col gap-2 pt-2">
                      <Link
                        href={nextPath}
                        className="w-full rounded-xl bg-slate-900 py-2.5 text-center text-xs font-semibold text-white transition-smooth hover:bg-slate-800"
                      >
                        Open AWY Assistant
                      </Link>
                      <button
                        type="button"
                        onClick={() => void signOut()}
                        className="w-full rounded-xl border border-slate-200 bg-white py-2 text-xs font-semibold text-slate-700 transition-smooth hover:bg-slate-50"
                      >
                        Sign Out
                      </button>
                    </div>
                  </div>
                ) : (
                  <>
                    <div>
                      <h2 className="text-lg font-bold text-slate-900">Sign in with Google</h2>
                      <p className="mt-1 text-xs text-slate-500">
                        Use your Google account to save preferences, vehicles, and test-drive
                        appointments securely.
                      </p>
                    </div>

                    {googleClientId ? (
                      <div className="space-y-3">
                        <div
                          ref={googleButtonRef}
                          className="flex min-h-[44px] items-center justify-center"
                        />
                        {!gsiReady && (
                          <div className="h-11 w-full rounded-full animate-awy-shimmer" />
                        )}
                        <button
                          type="button"
                          onClick={handleGooglePopup}
                          disabled={googleBusy}
                          className="flex w-full items-center justify-center gap-2.5 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-800 shadow-2xs transition-smooth hover:bg-slate-50 active:scale-[0.98] disabled:opacity-60"
                        >
                          {googleBusy ? (
                            <span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-300 border-t-indigo-600" />
                          ) : (
                            <GoogleLogo className="h-4 w-4" />
                          )}
                          <span>{googleBusy ? "Signing in with Google..." : "Continue with Google"}</span>
                        </button>
                      </div>
                    ) : (
                      <div className="space-y-3 rounded-2xl border border-amber-200 bg-amber-50/70 p-4 text-xs text-amber-900 animate-awy-enter">
                        <p className="font-semibold">Google OAuth Client ID Not Configured</p>
                        <p className="leading-relaxed text-amber-800">
                          Set <code className="rounded bg-amber-100 px-1 py-0.5 font-mono">GOOGLE_CLIENT_ID</code> in the backend environment or{" "}
                          <code className="rounded bg-amber-100 px-1 py-0.5 font-mono">NEXT_PUBLIC_GOOGLE_CLIENT_ID</code> in the frontend to enable Google Sign-In.
                        </p>
                        <button
                          type="button"
                          onClick={handleGooglePopup}
                          className="flex w-full items-center justify-center gap-2.5 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-xs font-semibold text-slate-700 transition-smooth hover:bg-slate-50 active:scale-[0.98]"
                        >
                          <GoogleLogo className="h-4 w-4" />
                          <span>Continue with Google</span>
                        </button>
                      </div>
                    )}

                    <label className="flex items-center gap-2 text-xs text-slate-600 cursor-pointer select-none">
                      <input
                        type="checkbox"
                        checked={rememberMe}
                        onChange={(e) => setRememberMe(e.target.checked)}
                        className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                      />
                      <span>Keep me signed in on this device</span>
                    </label>

                    {customerError && (
                      <div
                        role="alert"
                        className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700 animate-awy-enter"
                      >
                        {customerError}
                      </div>
                    )}

                    <div className="relative py-1">
                      <div className="absolute inset-0 flex items-center">
                        <span className="w-full border-t border-slate-200" />
                      </div>
                      <div className="relative flex justify-center text-[11px] uppercase">
                        <span className="bg-white px-2.5 font-medium text-slate-400">or</span>
                      </div>
                    </div>

                    <Link
                      href="/assistant"
                      className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition-smooth hover:bg-indigo-700"
                    >
                      <VoiceIcon className="h-4 w-4" />
                      <span>Continue as Guest to AWY</span>
                    </Link>
                  </>
                )}
              </FadeIn>
            ) : (
              <FadeIn className="mt-6 space-y-4">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">Dealership Staff Sign In</h2>
                  <p className="mt-1 text-xs text-slate-500">
                    Enter your issued dealership bearer credential to access leads, appointments,
                    and governance tools.
                  </p>
                </div>

                <form onSubmit={handleStaffSignIn} noValidate className="space-y-4">
                  <div>
                    <label htmlFor="staff-token-input" className="block text-xs font-medium text-slate-700">
                      Staff Bearer Credential
                    </label>
                    <div className="relative mt-1.5">
                      <input
                        id="staff-token-input"
                        type={showStaffToken ? "text" : "password"}
                        required
                        value={staffToken}
                        onChange={(e) => {
                          setStaffToken(e.target.value);
                          if (staffError) setStaffError(null);
                        }}
                        placeholder="Enter staff bearer token"
                        className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 pr-16 text-sm text-slate-900 outline-none transition-smooth focus:border-slate-900 focus:ring-2 focus:ring-slate-900/10"
                      />
                      <button
                        type="button"
                        onClick={() => setShowStaffToken((prev) => !prev)}
                        aria-label={showStaffToken ? "Hide credential" : "Show credential"}
                        className="absolute inset-y-1.5 right-1.5 rounded-lg px-2.5 text-xs font-semibold text-slate-600 transition-smooth hover:bg-slate-100 hover:text-slate-900"
                      >
                        {showStaffToken ? "Hide" : "Show"}
                      </button>
                    </div>
                  </div>

                  {staffError && (
                    <p
                      role="alert"
                      className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 animate-awy-enter"
                    >
                      {staffError}
                    </p>
                  )}

                  <button
                    type="submit"
                    disabled={staffBusy}
                    className="flex w-full items-center justify-center gap-2 rounded-xl bg-slate-900 py-2.5 text-sm font-semibold text-white transition-smooth hover:bg-slate-800 active:scale-[0.98] disabled:opacity-50"
                  >
                    {staffBusy && (
                      <span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-400 border-t-white" />
                    )}
                    <span>{staffBusy ? "Verifying Credential..." : "Sign In to Staff Portal"}</span>
                  </button>
                </form>

                <div className="text-center text-xs text-slate-500">
                  <Link href="/staff" className="font-medium text-indigo-700 hover:underline">
                    Open dedicated /staff portal directly
                  </Link>
                </div>
              </FadeIn>
            )}
          </div>
        </SlideUp>
      </main>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">
          Loading AWY Sign In...
        </div>
      }
    >
      <LoginContent />
    </Suspense>
  );
}
