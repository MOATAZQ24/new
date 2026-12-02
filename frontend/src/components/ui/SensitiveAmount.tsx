"use client";
/**
 * ==============================================================================
 * Investor Gate OS (IGOS) - Technical Operations Platform
 * Original Developer: Moataz Qasem (2026)
 * Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
 * ==============================================================================
 */

import React, { useState } from "react";
import { Eye, EyeOff } from "lucide-react";

interface FinancialPrivacyToggleProps {
  revealed: boolean;
  onToggle: () => void;
  className?: string;
}

/**
 * Wallet-style master eye button to reveal or mask all financial amounts on a page.
 */
export function FinancialPrivacyToggle({
  revealed,
  onToggle,
  className = "",
}: FinancialPrivacyToggleProps) {
  return (
    <button
      type="button"
      onClick={onToggle}
      aria-pressed={revealed}
      title={revealed ? "إخفاء الأرقام والمبالغ المالية" : "إظهار الأرقام والمبالغ المالية"}
      className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border text-xs font-bold transition-colors cursor-pointer ${
        revealed
          ? "border-[#123D32]/30 bg-[#123D32]/10 text-[#123D32] dark:text-emerald-300 dark:border-emerald-700/50 dark:bg-emerald-950/40"
          : "border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-2)] text-[var(--text-2)]"
      } ${className}`}
    >
      {revealed ? <EyeOff size={15} /> : <Eye size={15} />}
      <span>{revealed ? "إخفاء الأرقام" : "إظهار الأرقام"}</span>
    </button>
  );
}

interface SensitiveAmountProps {
  amount: number | null | undefined;
  currency?: string;
  suffix?: string;
  revealed: boolean;
  className?: string;
  maskText?: string;
  allowInlineToggle?: boolean;
}

/**
 * Wallet-style sensitive monetary display.
 * Masked by default (`•••••• ر.س`) unless `revealed` is true or clicked inline.
 */
export function SensitiveAmount({
  amount,
  currency = "ر.س",
  suffix = "",
  revealed,
  className = "",
  maskText = "••••••",
  allowInlineToggle = true,
}: SensitiveAmountProps) {
  const [localReveal, setLocalReveal] = useState(false);
  const isVisible = revealed || localReveal;

  const formatted =
    typeof amount === "number" && !Number.isNaN(amount)
      ? `${amount.toLocaleString("en-US")}${currency ? ` ${currency}` : ""}${suffix ? ` ${suffix}` : ""}`
      : "—";

  if (!allowInlineToggle) {
    return (
      <span className={`font-mono ${className}`} dir="ltr">
        {isVisible ? formatted : `${maskText}${currency ? ` ${currency}` : ""}`}
      </span>
    );
  }

  return (
    <button
      type="button"
      onClick={(e) => {
        e.stopPropagation();
        setLocalReveal((prev) => !prev);
      }}
      title={isVisible ? "اضغط لإخفاء المبلغ" : "اضغط لإظهار المبلغ"}
      className={`inline-flex items-center gap-1.5 font-mono transition-opacity hover:opacity-80 cursor-pointer ${className}`}
      dir="ltr"
    >
      <span>{isVisible ? formatted : `${maskText}${currency ? ` ${currency}` : ""}`}</span>
      <span className="text-[var(--text-3)] opacity-70" aria-hidden="true">
        {isVisible ? <EyeOff size={13} /> : <Eye size={13} />}
      </span>
    </button>
  );
}
