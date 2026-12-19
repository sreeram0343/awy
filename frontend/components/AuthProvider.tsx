"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { API_V1_BASE } from "../lib/api";

export interface AuthCustomer {
  id: string;
  dealership_id: string;
  name: string;
  email?: string | null;
  picture?: string | null;
  preferred_language: "en" | "ml" | string;
  auth_provider: string;
}

interface AuthContextValue {
  user: AuthCustomer | null;
  token: string | null;
  loading: boolean;
  googleEnabled: boolean;
  googleClientId: string | null;
  signInWithGoogleCredential: (
    credential: string,
    preferredLanguage?: "en" | "ml",
    rememberMe?: boolean
  ) => Promise<AuthCustomer>;
  signInWithGoogleAccessToken: (
    accessToken: string,
    preferredLanguage?: "en" | "ml",
    rememberMe?: boolean
  ) => Promise<AuthCustomer>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

const TOKEN_KEY = "awy_customer_token";
const PROFILE_KEY = "awy_customer_profile";
const CUSTOMER_ID_KEY = "awy_customer_id";

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthCustomer | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [googleClientId, setGoogleClientId] = useState<string | null>(
    process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID?.trim() || null
  );

  const persistSession = useCallback(
    (nextToken: string, nextUser: AuthCustomer, rememberMe = true) => {
      setToken(nextToken);
      setUser(nextUser);
      try {
        const primary = rememberMe ? window.localStorage : window.sessionStorage;
        const secondary = rememberMe ? window.sessionStorage : window.localStorage;
        secondary.removeItem(TOKEN_KEY);
        secondary.removeItem(PROFILE_KEY);
        primary.setItem(TOKEN_KEY, nextToken);
        primary.setItem(PROFILE_KEY, JSON.stringify(nextUser));
        window.localStorage.setItem(CUSTOMER_ID_KEY, nextUser.id);
      } catch {
        // Ignore storage failures in restricted contexts
      }
    },
    []
  );

  const clearSession = useCallback(() => {
    setToken(null);
    setUser(null);
    try {
      window.localStorage.removeItem(TOKEN_KEY);
      window.localStorage.removeItem(PROFILE_KEY);
      window.localStorage.removeItem(CUSTOMER_ID_KEY);
      window.sessionStorage.removeItem(TOKEN_KEY);
      window.sessionStorage.removeItem(PROFILE_KEY);
    } catch {
      // Ignore storage failures
    }
  }, []);

  useEffect(() => {
    let active = true;
    const bootstrap = async () => {
      try {
        const cfgPromise = fetch(`${API_V1_BASE}/auth/config`)
          .then((r) => (r.ok ? r.json() : null))
          .catch(() => null);

        let savedToken: string | null = null;
        let savedProfile: AuthCustomer | null = null;
        let persistedInLocal = true;
        try {
          savedToken = window.localStorage.getItem(TOKEN_KEY);
          let rawProfile = window.localStorage.getItem(PROFILE_KEY);
          if (!savedToken) {
            savedToken = window.sessionStorage.getItem(TOKEN_KEY);
            rawProfile = window.sessionStorage.getItem(PROFILE_KEY);
            persistedInLocal = false;
          }
          if (rawProfile) savedProfile = JSON.parse(rawProfile) as AuthCustomer;
        } catch {
          // ignore
        }

        if (savedToken && savedProfile && active) {
          setToken(savedToken);
          setUser(savedProfile);
        }

        const cfgJson = await cfgPromise;
        const remoteClientId = cfgJson?.data?.google_client_id;
        if (active && typeof remoteClientId === "string" && remoteClientId.trim()) {
          setGoogleClientId(remoteClientId.trim());
        }

        if (savedToken) {
          const meRes = await fetch(`${API_V1_BASE}/auth/me`, {
            headers: { Authorization: `Bearer ${savedToken}` },
          });
          if (!active) return;
          if (meRes.ok) {
            const meJson = await meRes.json();
            if (meJson?.data) {
              persistSession(savedToken, meJson.data as AuthCustomer, persistedInLocal);
            }
          } else if (meRes.status === 401) {
            clearSession();
          }
        }
      } catch {
        // Offline/dev API unreachable: preserve local profile until next check
      } finally {
        if (active) setLoading(false);
      }
    };
    void bootstrap();
    return () => {
      active = false;
    };
  }, [clearSession, persistSession]);

  const exchangeGoogleToken = useCallback(
    async (
      body: { credential?: string; access_token?: string; preferred_language?: "en" | "ml" },
      rememberMe = true
    ): Promise<AuthCustomer> => {
      const res = await fetch(`${API_V1_BASE}/auth/google`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          dealership_id: "apex-kerala-01",
          ...body,
        }),
      });
      const json = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(json?.detail || `Google sign-in failed (${res.status})`);
      }
      const nextToken = json.data?.token as string;
      const nextUser = json.data?.customer as AuthCustomer;
      if (!nextToken || !nextUser?.id) {
        throw new Error("Invalid authentication response from AWY backend.");
      }
      persistSession(nextToken, nextUser, rememberMe);
      return nextUser;
    },
    [persistSession]
  );

  const signInWithGoogleCredential = useCallback(
    (credential: string, preferredLanguage: "en" | "ml" = "en", rememberMe = true) =>
      exchangeGoogleToken({ credential, preferred_language: preferredLanguage }, rememberMe),
    [exchangeGoogleToken]
  );

  const signInWithGoogleAccessToken = useCallback(
    (accessToken: string, preferredLanguage: "en" | "ml" = "en", rememberMe = true) =>
      exchangeGoogleToken({ access_token: accessToken, preferred_language: preferredLanguage }, rememberMe),
    [exchangeGoogleToken]
  );

  const signOut = useCallback(async () => {
    try {
      await fetch(`${API_V1_BASE}/auth/logout`, { method: "POST" });
    } catch {
      // Non-blocking
    }
    clearSession();
  }, [clearSession]);

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        googleEnabled: Boolean(googleClientId),
        googleClientId,
        signInWithGoogleCredential,
        signInWithGoogleAccessToken,
        signOut,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside <AuthProvider />");
  }
  return ctx;
}
