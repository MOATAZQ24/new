"use client";
/**
 * ==============================================================================
 * Investor Gate OS (IGOS) - Technical Operations Platform
 * Original Developer: Moataz Qasem (2026)
 * Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
 * ==============================================================================
 */

import React from "react";
import { Hourglass, PlayCircle, CheckCircle2, Clock } from "lucide-react";

interface TasksKpiCardsProps {
  total: number;
  newCount: number;
  inProgressCount: number;
  completedCount: number;
  overdueCount: number;
  completionRate?: number;
  activeFilter?: string;
  onFilterClick?: (filterKey: string) => void;
}

export function TasksKpiCards({
  total,
  newCount,
  inProgressCount,
  completedCount,
  overdueCount,
  completionRate,
  activeFilter,
  onFilterClick,
}: TasksKpiCardsProps) {
  const rate =
    completionRate !== undefined
      ? completionRate
      : total > 0
      ? Math.round((completedCount / total) * 100)
      : 0;

  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
      {/* 1. بانتظار القبول */}
      <button
        type="button"
        onClick={() => onFilterClick?.(activeFilter === "new" ? "all" : "new")}
        className={`igos-card-interactive bg-[var(--surface)] dark:bg-slate-900 border rounded-2xl p-4 text-right cursor-pointer shadow-xs flex flex-col justify-between ${
          activeFilter === "new"
            ? "border-indigo-500 ring-2 ring-indigo-500/15"
            : "border-[var(--border)] dark:border-slate-800 hover:border-indigo-300"
        }`}
      >
        <div className="flex items-center justify-between w-full">
          <span className="text-xs font-semibold text-[var(--text-3)] dark:text-slate-400">
            بانتظار القبول
          </span>
          <div className="w-8 h-8 rounded-xl bg-indigo-50 dark:bg-indigo-950/40 text-indigo-600 dark:text-indigo-400 flex items-center justify-center">
            <Hourglass size={16} />
          </div>
        </div>
        <div className="mt-3 flex items-baseline justify-between">
          <span className="text-2xl font-black text-[var(--text)] dark:text-white tracking-tight">
            {newCount}
          </span>
          <span className="text-[11px] text-[var(--text-3)]">من {total}</span>
        </div>
      </button>

      {/* 2. قيد التنفيذ */}
      <button
        type="button"
        onClick={() => onFilterClick?.(activeFilter === "in_progress" ? "all" : "in_progress")}
        className={`igos-card-interactive bg-[var(--surface)] dark:bg-slate-900 border rounded-2xl p-4 text-right cursor-pointer shadow-xs flex flex-col justify-between ${
          activeFilter === "in_progress"
            ? "border-sky-500 ring-2 ring-sky-500/15"
            : "border-[var(--border)] dark:border-slate-800 hover:border-sky-300"
        }`}
      >
        <div className="flex items-center justify-between w-full">
          <span className="text-xs font-semibold text-[var(--text-3)] dark:text-slate-400">
            قيد التنفيذ
          </span>
          <div className="w-8 h-8 rounded-xl bg-sky-50 dark:bg-sky-950/40 text-sky-600 dark:text-sky-400 flex items-center justify-center">
            <PlayCircle size={16} />
          </div>
        </div>
        <div className="mt-3 flex items-baseline justify-between">
          <span className="text-2xl font-black text-[var(--text)] dark:text-white tracking-tight">
            {inProgressCount}
          </span>
          <span className="text-[11px] text-[var(--text-3)]">نشطة الآن</span>
        </div>
      </button>

      {/* 3. متأخرة (Time-based Overlay) */}
      <button
        type="button"
        onClick={() => onFilterClick?.(activeFilter === "overdue" ? "all" : "overdue")}
        className={`igos-card-interactive bg-[var(--surface)] dark:bg-slate-900 border rounded-2xl p-4 text-right cursor-pointer shadow-xs flex flex-col justify-between ${
          activeFilter === "overdue"
            ? "border-rose-500 ring-2 ring-rose-500/15"
            : overdueCount > 0
            ? "border-rose-200 dark:border-rose-900/60 hover:border-rose-400"
            : "border-[var(--border)] dark:border-slate-800 hover:border-rose-300"
        }`}
      >
        <div className="flex items-center justify-between w-full">
          <span className="text-xs font-semibold text-[var(--text-3)] dark:text-slate-400">
            متأخرة عن الموعد
          </span>
          <div className="w-8 h-8 rounded-xl bg-rose-50 dark:bg-rose-950/40 text-rose-600 dark:text-rose-400 flex items-center justify-center">
            <Clock size={16} />
          </div>
        </div>
        <div className="mt-3 flex items-baseline justify-between">
          <span className={`text-2xl font-black tracking-tight ${overdueCount > 0 ? "text-rose-600 dark:text-rose-400" : "text-[var(--text)] dark:text-white"}`}>
            {overdueCount}
          </span>
          <span className="text-[11px] text-[var(--text-3)]">تحتاج متابعة</span>
        </div>
      </button>

      {/* 4. مكتملة + نسبة الإنجاز الفعلية */}
      <button
        type="button"
        onClick={() => onFilterClick?.(activeFilter === "completed" ? "all" : "completed")}
        className={`igos-card-interactive bg-[var(--surface)] dark:bg-slate-900 border rounded-2xl p-4 text-right cursor-pointer shadow-xs flex flex-col justify-between ${
          activeFilter === "completed"
            ? "border-emerald-500 ring-2 ring-emerald-500/15"
            : "border-[var(--border)] dark:border-slate-800 hover:border-emerald-300"
        }`}
      >
        <div className="flex items-center justify-between w-full">
          <span className="text-xs font-semibold text-[var(--text-3)] dark:text-slate-400">
            مكتملة
          </span>
          <div className="w-8 h-8 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 dark:text-emerald-400 flex items-center justify-center">
            <CheckCircle2 size={16} />
          </div>
        </div>
        <div className="mt-3 flex items-baseline justify-between">
          <span className="text-2xl font-black text-[var(--text)] dark:text-white tracking-tight">
            {completedCount}
          </span>
          <span className="px-2 py-0.5 rounded-full text-[11px] font-bold bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300">
            {rate}% إنجاز
          </span>
        </div>
      </button>
    </div>
  );
}
