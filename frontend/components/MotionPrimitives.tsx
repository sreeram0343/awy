"use client";

import React from "react";

interface AnimatedProps {
  children: React.ReactNode;
  className?: string;
  delayMs?: number;
}

export const FadeIn: React.FC<AnimatedProps> = ({ children, className = "", delayMs = 0 }) => (
  <div
    className={`animate-awy-fade ${className}`}
    style={delayMs ? { animationDelay: `${delayMs}ms` } : undefined}
  >
    {children}
  </div>
);

export const SlideUp: React.FC<AnimatedProps> = ({ children, className = "", delayMs = 0 }) => (
  <div
    className={`animate-awy-enter ${className}`}
    style={delayMs ? { animationDelay: `${delayMs}ms` } : undefined}
  >
    {children}
  </div>
);

export const TabTransition: React.FC<{ tabKey: string; children: React.ReactNode; className?: string }> = ({
  tabKey,
  children,
  className = "",
}) => (
  <div key={tabKey} className={`animate-awy-enter ${className}`}>
    {children}
  </div>
);

export const AnimatedModalShell: React.FC<{
  isOpen: boolean;
  onClose: () => void;
  children: React.ReactNode;
  maxWidthClass?: string;
  ariaLabel?: string;
}> = ({ isOpen, onClose, children, maxWidthClass = "max-w-md", ariaLabel }) => {
  if (!isOpen) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        onClick={onClose}
        className="fixed inset-0 bg-slate-900/35 backdrop-blur-xs animate-awy-fade"
      />
      <div
        role="dialog"
        aria-modal="true"
        aria-label={ariaLabel}
        className={`relative z-10 w-full ${maxWidthClass} animate-awy-modal`}
      >
        {children}
      </div>
    </div>
  );
};
