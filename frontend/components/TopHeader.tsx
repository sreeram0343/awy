"use client";

import React from "react";
import Link from "next/link";
import { SearchIcon } from "./AwyIcons";
import { useAuth } from "./AuthProvider";

interface TopHeaderProps {
  onOpenMobileMenu?: () => void;
  onOpenCommandPalette: () => void;
  language: "en" | "ml";
  setLanguage: (lang: "en" | "ml") => void;
}

export const TopHeader: React.FC<TopHeaderProps> = ({
  onOpenMobileMenu,
  onOpenCommandPalette,
  language,
  setLanguage,
}) => {
  const { user, signOut } = useAuth();
  return (
    <header className="sticky top-0 z-30 flex h-16 w-full items-center justify-between border-b border-slate-200/80 bg-white/95 px-4 backdrop-blur-xs sm:px-6 lg:px-8">
      <div className="flex flex-1 items-center space-x-3">
        <button
          onClick={onOpenMobileMenu}
          className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-slate-600 md:hidden hover:bg-slate-50"
          aria-label="Toggle navigation"
        >
          <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 12h16M4 18h16" />
          </svg>
        </button>

        <button
          type="button"
          onClick={onOpenCommandPalette}
          className="group flex w-full max-w-md items-center justify-between rounded-xl border border-slate-200 bg-slate-50/70 px-3.5 py-2 text-left text-sm text-slate-500 transition-colors hover:border-slate-300 hover:bg-white"
        >
          <span className="flex items-center space-x-2.5">
            <SearchIcon className="h-4 w-4 text-slate-400 group-hover:text-slate-600" />
            <span className="text-xs sm:text-sm text-slate-500">
              Ask AWY about cars, bikes, EMI, or test drives...
            </span>
          </span>
          <span className="hidden sm:inline-flex items-center space-x-1 rounded-md border border-slate-200 bg-white px-1.5 py-0.5 text-[11px] font-semibold text-slate-500">
            <span>⌘</span>
            <span>K</span>
          </span>
        </button>
      </div>

      <div className="flex items-center space-x-3">
        <div
          className="flex items-center rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs"
          role="group"
          aria-label="Language Selector"
        >
          <button
            type="button"
            onClick={() => setLanguage("en")}
            className={`rounded-md px-2.5 py-1 font-semibold transition ${
              language === "en" ? "bg-white text-indigo-700 shadow-2xs" : "text-slate-500 hover:text-slate-800"
            }`}
          >
            EN
          </button>
          <button
            type="button"
            onClick={() => setLanguage("ml")}
            className={`rounded-md px-2.5 py-1 font-semibold transition ${
              language === "ml" ? "bg-white text-indigo-700 shadow-2xs" : "text-slate-500 hover:text-slate-800"
            }`}
          >
            മലയാളം
          </button>
        </div>

        <Link
          href="/"
          className="hidden sm:inline-flex items-center rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50 hover:text-slate-900 transition"
        >
          Overview
        </Link>
        {user ? (
          <div className="flex items-center gap-2">
            <span className="hidden md:inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50/70 px-2.5 py-1 text-xs font-semibold text-emerald-800">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-600" />
              <span className="max-w-[120px] truncate">{user.name}</span>
            </span>
            <button
              type="button"
              onClick={() => void signOut()}
              className="inline-flex items-center rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-600 transition-smooth hover:bg-slate-50 hover:text-slate-900"
            >
              Sign Out
            </button>
          </div>
        ) : (
          <Link
            href="/login"
            className="inline-flex items-center rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition-smooth hover:border-indigo-300 hover:text-indigo-700"
          >
            Sign In
          </Link>
        )}
        <Link
          href="/staff"
          className="hidden sm:inline-flex items-center rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-indigo-300 hover:text-indigo-700 transition-smooth"
        >
          For Dealerships
        </Link>
      </div>
    </header>
  );
};
