"use client";
/**
 * ==============================================================================
 * Investor Gate OS (IGOS) - Technical Operations Platform
 * Original Developer: Moataz Qasem (2026)
 * Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
 * ==============================================================================
 */

import React, { useState } from "react";
import Link from "next/link";
import { ArrowUpRight, CheckSquare, Headphones, Laptop, FileText } from "lucide-react";

export type EntityKind = "task" | "ticket" | "asset" | "request";

interface EntityChipProps {
  kind: EntityKind;
  code: string;
  label?: string;
  subtitle?: string;
  status?: string;
  href: string;
}

const KIND_META: Record<EntityKind, { title: string; icon: React.ReactNode; badgeCls: string }> = {
  task: {
    title: "مهمة مرتبطة",
    icon: <CheckSquare size={12} />,
    badgeCls: "bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-950/40 dark:text-sky-300 dark:border-sky-800",
  },
  ticket: {
    title: "تذكرة دعم",
    icon: <Headphones size={12} />,
    badgeCls: "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800",
  },
  asset: {
    title: "أصل تقني",
    icon: <Laptop size={12} />,
    badgeCls: "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800",
  },
  request: {
    title: "طلب تشغيلي",
    icon: <FileText size={12} />,
    badgeCls: "bg-indigo-50 text-indigo-800 border-indigo-200 dark:bg-indigo-950/40 dark:text-indigo-300 dark:border-indigo-800",
  },
};

export function EntityChip({ kind, code, label, subtitle, status, href }: EntityChipProps) {
  const [open, setOpen] = useState(false);
  const meta = KIND_META[kind];

  return (
    <span
      className="relative inline-flex items-center"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)}
      onBlur={() => setOpen(false)}
    >
      <Link
        href={href}
        onClick={(e) => e.stopPropagation()}
        className={`igos-entity-chip inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full border text-[11px] font-bold ${meta.badgeCls}`}
      >
        {meta.icon}
        <span dir="ltr" className="font-mono">{code}</span>
        {label && <span className="truncate max-w-[140px]">{label}</span>}
        <ArrowUpRight size={11} className="opacity-70 shrink-0" />
      </Link>

      {open && (
        <span
          role="tooltip"
          className="igos-popover-in pointer-events-none absolute z-50 bottom-full mb-2 start-0 w-60 p-3 rounded-xl border border-[var(--border)] bg-[var(--surface)] text-[var(--text)] shadow-lg text-xs space-y-1 text-start"
        >
          <span className="flex items-center justify-between text-[10px] font-bold text-[var(--text-3)]">
            <span>{meta.title}</span>
            {status && <span className="text-[var(--primary)]">{status}</span>}
          </span>
          <span className="block font-bold text-[var(--text)] truncate">{label || code}</span>
          {subtitle && <span className="block text-[11px] text-[var(--text-2)] line-clamp-2">{subtitle}</span>}
          <span className="block text-[10px] text-[var(--text-3)] pt-1">انقر لفتح السجل الكامل</span>
        </span>
      )}
    </span>
  );
}
