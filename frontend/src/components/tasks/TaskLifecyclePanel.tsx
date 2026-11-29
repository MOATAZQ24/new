"use client";
/**
 * ==============================================================================
 * Investor Gate OS (IGOS) - Technical Operations Platform
 * Original Developer: Moataz Qasem (2026)
 * Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
 * ==============================================================================
 */

import React, { useState } from "react";
import { Archive, CalendarClock, CheckCircle2, RotateCcw, Scale } from "lucide-react";
import { api } from "@/lib/api";
import { useToast } from "@/context/ToastContext";

export interface PendingChangeRequest {
  request_type: "deadline" | "scope" | "resources";
  reason: string;
  proposed_due_date?: string | null;
  proposed_notes?: string | null;
  requested_by_name?: string;
  status: "pending" | "approved" | "rejected";
  decision_notes?: string | null;
}

interface TaskLifecyclePanelProps {
  taskId: string;
  status: string;
  canManage: boolean;
  pendingChangeRequest?: PendingChangeRequest | null;
  onRefresh: () => void;
}

const REWORK_REASONS = [
  { code: "incomplete", label: "نواقص — طلب استكمال" },
  { code: "incorrect_result", label: "نتيجة خاطئة — طلب تصحيح" },
  { code: "non_compliant", label: "مخالفة معيار — عدم امتثال" },
  { code: "missing_evidence", label: "أدلة ناقصة — إرفاق الأدلة" },
];

export function TaskLifecyclePanel({
  taskId,
  status,
  canManage,
  pendingChangeRequest,
  onRefresh,
}: TaskLifecyclePanelProps) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);

  // Change / Extension request UI
  const [showChangeForm, setShowChangeForm] = useState(false);
  const [reqType, setReqType] = useState<"deadline" | "scope" | "resources">("deadline");
  const [reqReason, setReqReason] = useState("");
  const [proposedDue, setProposedDue] = useState("");

  // Structured rework UI
  const [showReworkBox, setShowReworkBox] = useState(false);
  const [reworkCode, setReworkCode] = useState("incomplete");
  const [reworkNotes, setReworkNotes] = useState("");

  // Objection resolution UI (for Rejected tasks)
  const [objNotes, setObjNotes] = useState("");

  const hasPendingChange = pendingChangeRequest?.status === "pending";
  const canRequestChange = ["Assigned", "Accepted", "In Progress", "Blocked", "Rework Required"].includes(status);
  const isRejected = status === "Rejected";
  const isReview = status === "Submitted for Review";
  const isArchivable = status === "Completed" || status === "Cancelled";

  if (!hasPendingChange && !canRequestChange && !isRejected && !isReview && !isArchivable) {
    return null;
  }

  const submitChangeRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reqReason.trim()) return;
    setBusy(true);
    try {
      await api.post(`/tasks/${taskId}/change-request`, {
        request_type: reqType,
        reason: reqReason.trim(),
        proposed_due_date: proposedDue || undefined,
      });
      toast.success("تم إرسال طلب التعديل للمدير للمراجعة");
      setReqReason("");
      setProposedDue("");
      setShowChangeForm(false);
      onRefresh();
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "تعذر إرسال طلب التعديل");
    } finally {
      setBusy(false);
    }
  };

  const decideChangeRequest = async (decision: "approve" | "reject") => {
    setBusy(true);
    try {
      await api.post(`/tasks/${taskId}/change-request/decide`, { decision, require_reack: true });
      toast.success(decision === "approve" ? "تم اعتماد التعديل وتحديث المهمة" : "تم رفض طلب التعديل");
      onRefresh();
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "تعذر تنفيذ القرار");
    } finally {
      setBusy(false);
    }
  };

  const resolveObjection = async (decision: "confirm_assignment" | "add_support" | "cancel") => {
    setBusy(true);
    try {
      await api.post(`/tasks/${taskId}/objection/resolve`, {
        decision,
        notes: objNotes.trim() || undefined,
      });
      toast.success("تم تنفيذ قرار مراجعة الاعتراض بنجاح");
      setObjNotes("");
      onRefresh();
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "تعذر معالجة الاعتراض");
    } finally {
      setBusy(false);
    }
  };

  const submitStructuredRework = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.post(`/tasks/${taskId}/rework`, {
        rework_reason_code: reworkCode,
        review_notes: reworkNotes.trim() || undefined,
      });
      toast.success("تم إعادة المهمة للموظف مع توضيح سبب التعديل");
      setReworkNotes("");
      setShowReworkBox(false);
      onRefresh();
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "تعذر إعادة المهمة");
    } finally {
      setBusy(false);
    }
  };

  const handleArchive = async () => {
    setBusy(true);
    try {
      await api.post(`/tasks/${taskId}/archive`);
      toast.success("تمت أرشفة المهمة وحفظ سجلها بنجاح");
      onRefresh();
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "تعذرت الأرشفة");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-2.5 text-xs">
      {/* Pending Change Request Banner (Nodes P->Q / AH/AI->AJ) */}
      {hasPendingChange && pendingChangeRequest && (
        <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 space-y-2">
          <div className="font-bold text-amber-900 dark:text-amber-200 flex items-center gap-1.5">
            <CalendarClock size={14} />
            <span>
              طلب تعديل معلق ({pendingChangeRequest.request_type === "deadline" ? "تمديد موعد" : pendingChangeRequest.request_type === "scope" ? "تغيير نطاق" : "موارد إضافية"})
            </span>
          </div>
          <p className="text-[11px] text-amber-800 dark:text-amber-300">{pendingChangeRequest.reason}</p>
          {pendingChangeRequest.proposed_due_date && (
            <div className="text-[11px] font-mono text-amber-700">
              الموعد المقترح: {pendingChangeRequest.proposed_due_date}
            </div>
          )}
          {canManage && (
            <div className="flex items-center gap-2 pt-1">
              <button
                type="button"
                disabled={busy}
                onClick={() => void decideChangeRequest("approve")}
                className="px-3 py-1 rounded-lg bg-[#123D32] hover:bg-[#187A5A] text-white font-bold cursor-pointer disabled:opacity-50"
              >
                ✓ موافقة وتحديث المهمة
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => void decideChangeRequest("reject")}
                className="px-3 py-1 rounded-lg border border-rose-300 bg-white dark:bg-slate-900 text-rose-700 font-bold cursor-pointer disabled:opacity-50"
              >
                رفض الطلب
              </button>
            </div>
          )}
        </div>
      )}

      {/* Manager Objection Resolution (Nodes S->T) */}
      {isRejected && canManage && (
        <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-800 space-y-2">
          <div className="font-bold text-rose-800 dark:text-rose-200 flex items-center gap-1.5">
            <Scale size={14} />
            <span>مراجعة اعتراض الموظف واتخاذ القرار</span>
          </div>
          <input
            type="text"
            value={objNotes}
            onChange={(e) => setObjNotes(e.target.value)}
            placeholder="توثيق قرار المسؤول (اختياري)..."
            className="w-full px-2.5 py-1.5 rounded-lg border border-rose-200 bg-white dark:bg-slate-900 text-xs outline-none"
          />
          <div className="flex flex-wrap gap-1.5">
            <button
              type="button"
              disabled={busy}
              onClick={() => void resolveObjection("confirm_assignment")}
              className="px-2.5 py-1 rounded-lg bg-[#123D32] text-white font-bold cursor-pointer"
            >
              تثبيت الإسناد
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void resolveObjection("add_support")}
              className="px-2.5 py-1 rounded-lg bg-sky-600 text-white font-bold cursor-pointer"
            >
              توفير دعم وموارد
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void resolveObjection("cancel")}
              className="px-2.5 py-1 rounded-lg border border-rose-300 bg-white text-rose-700 font-bold cursor-pointer"
            >
              إلغاء مع توثيق القرار
            </button>
          </div>
        </div>
      )}

      {/* Structured Review Rework (Nodes AR->AS->AT/AU/AV/AW) */}
      {isReview && canManage && (
        <div className="p-3 rounded-xl bg-indigo-50/70 dark:bg-indigo-950/30 border border-indigo-200 dark:border-indigo-800 space-y-2">
          <div className="flex items-center justify-between">
            <span className="font-bold text-indigo-900 dark:text-indigo-200 flex items-center gap-1.5">
              <CheckCircle2 size={14} />
              <span>بوابة مراجعة واعتماد المهمة</span>
            </span>
            <button
              type="button"
              onClick={() => setShowReworkBox((v) => !v)}
              className="px-2.5 py-1 rounded-lg border border-indigo-300 bg-white dark:bg-slate-900 text-indigo-800 font-bold cursor-pointer"
            >
              <RotateCcw size={12} className="inline me-1" />
              إعادة للموظف بسبب محدد
            </button>
          </div>
          {showReworkBox && (
            <form onSubmit={submitStructuredRework} className="space-y-2 pt-1">
              <select
                value={reworkCode}
                onChange={(e) => setReworkCode(e.target.value)}
                className="w-full px-2.5 py-1.5 rounded-lg border border-indigo-200 bg-white dark:bg-slate-900 font-bold"
              >
                {REWORK_REASONS.map((r) => (
                  <option key={r.code} value={r.code}>
                    {r.label}
                  </option>
                ))}
              </select>
              <input
                type="text"
                value={reworkNotes}
                onChange={(e) => setReworkNotes(e.target.value)}
                placeholder="ملاحظات التصحيح أو الأدلة المطلوبة..."
                className="w-full px-2.5 py-1.5 rounded-lg border border-indigo-200 bg-white dark:bg-slate-900 outline-none"
              />
              <button
                type="submit"
                disabled={busy}
                className="px-3 py-1.5 rounded-lg bg-indigo-700 text-white font-bold cursor-pointer disabled:opacity-50"
              >
                إرسال وإعادة للتنفيذ
              </button>
            </form>
          )}
        </div>
      )}

      {/* Contextual Action Pills: Request Change / Archive */}
      <div className="flex flex-wrap items-center gap-2">
        {canRequestChange && !hasPendingChange && (
          <button
            type="button"
            onClick={() => setShowChangeForm((v) => !v)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] hover:border-[#187A5A] text-[var(--text)] font-bold transition cursor-pointer"
          >
            <CalendarClock size={13} />
            <span>طلب تمديد موعد / تغيير نطاق</span>
          </button>
        )}

        {isArchivable && canManage && (
          <button
            type="button"
            disabled={busy}
            onClick={() => void handleArchive()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] hover:border-[#123D32] text-[var(--text)] font-bold transition cursor-pointer disabled:opacity-50"
          >
            <Archive size={13} />
            <span>أرشفة المهمة رسمياً</span>
          </button>
        )}

        {canManage && status === "On Hold" && (
          <button
            type="button"
            disabled={busy}
            onClick={async () => {
              setBusy(true);
              try {
                await api.post(`/tasks/${taskId}/resume`);
                toast.success("تم استئناف المهمة وإعادة تفعيل SLA");
                onRefresh();
              } catch (err) {
                toast.error(err instanceof Error ? err.message : "فشل استئناف المهمة");
              } finally {
                setBusy(false);
              }
            }}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold transition cursor-pointer disabled:opacity-50"
          >
            <span>استئناف المهمة</span>
          </button>
        )}

        {canManage && ["Accepted", "In Progress", "Rework Required"].includes(status) && (
          <button
            type="button"
            disabled={busy}
            onClick={async () => {
              const reason = window.prompt("أدخل سبب الإيقاف المؤقت (On Hold):");
              if (!reason || !reason.trim()) return;
              setBusy(true);
              try {
                await api.post(`/tasks/${taskId}/hold`, { reason: reason.trim() });
                toast.success("تم إيقاف المهمة مؤقتاً وتعليق SLA");
                onRefresh();
              } catch (err) {
                toast.error(err instanceof Error ? err.message : "فشل الإيقاف المؤقت");
              } finally {
                setBusy(false);
              }
            }}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-amber-300 bg-amber-50 dark:bg-amber-950/30 text-amber-800 dark:text-amber-300 font-bold transition cursor-pointer disabled:opacity-50"
          >
            <span>إيقاف مؤقت (On Hold)</span>
          </button>
        )}
      </div>

      {showChangeForm && (
        <form onSubmit={submitChangeRequest} className="p-3 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] space-y-2">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            <select
              value={reqType}
              onChange={(e) => setReqType(e.target.value as "deadline" | "scope" | "resources")}
              className="px-2.5 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] font-bold"
            >
              <option value="deadline">تمديد الموعد النهائي</option>
              <option value="scope">تعديل النطاق / أعمال إضافية</option>
              <option value="resources">طلب موارد أو صلاحيات</option>
            </select>
            <input
              type="date"
              value={proposedDue}
              onChange={(e) => setProposedDue(e.target.value)}
              className="px-2.5 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] font-mono"
            />
          </div>
          <input
            type="text"
            required
            value={reqReason}
            onChange={(e) => setReqReason(e.target.value)}
            placeholder="سبب طلب التعديل أو الأثر التشغيلي *"
            className="w-full px-2.5 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] outline-none"
          />
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowChangeForm(false)} className="px-3 py-1 text-[var(--text-3)] cursor-pointer">
              إلغاء
            </button>
            <button
              type="submit"
              disabled={busy}
              className="px-3.5 py-1 rounded-lg bg-[#123D32] text-white font-bold cursor-pointer disabled:opacity-50"
            >
              إرسال للمدير
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
