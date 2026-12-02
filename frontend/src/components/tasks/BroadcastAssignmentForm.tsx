"use client";
/**
 * ==============================================================================
 * Investor Gate OS (IGOS) - Technical Operations Platform
 * Original Developer: Moataz Qasem (2026)
 * Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
 * ==============================================================================
 */

import React, { useEffect, useRef, useState } from "react";
import { Users, Building2, MapPin, Globe, Zap, CalendarDays, Send, Paperclip } from "lucide-react";
import { api } from "@/lib/api";
import { useToast } from "@/context/ToastContext";
import EmployeeCombobox, { type EmployeeOption } from "@/components/ui/EmployeeCombobox";
import RelativeScheduler from "@/components/tasks/RelativeScheduler";

type TargetType = "employees" | "department" | "branch" | "company";
type BroadcastMode = "individual" | "shared" | "announcement";
type TimingMode = "urgent" | "scheduled";

interface DeptOption {
  id: string;
  department_name: string;
}

interface BranchOption {
  id: string;
  branch_name: string;
}

interface PreviewData {
  count: number;
  telegram_linked_count: number;
  recipients: { id: string; full_name: string; job_title?: string | null; is_telegram_linked: boolean }[];
}

interface BroadcastAssignmentFormProps {
  companyId?: string;
  initialMode?: BroadcastMode;
  onCancel: () => void;
  onSuccess: (message: string) => void;
}

const URGENT_PRESETS: { label: string; minutes: number; priority: string }[] = [
  { label: "خلال ساعة (طارئ)", minutes: 60, priority: "Critical" },
  { label: "خلال 4 ساعات (عاجل)", minutes: 240, priority: "Urgent" },
  { label: "نهاية اليوم", minutes: 480, priority: "High" },
];

export function BroadcastAssignmentForm({
  companyId,
  initialMode = "individual",
  onCancel,
  onSuccess,
}: BroadcastAssignmentFormProps) {
  const toast = useToast();

  // Step 1: Audience target
  const [targetType, setTargetType] = useState<TargetType>("department");
  const [recipients, setRecipients] = useState<EmployeeOption[]>([]);
  const [departments, setDepartments] = useState<DeptOption[]>([]);
  const [branches, setBranches] = useState<BranchOption[]>([]);
  const [selectedDeptId, setSelectedDeptId] = useState("");
  const [selectedBranchId, setSelectedBranchId] = useState("");
  const [preview, setPreview] = useState<PreviewData | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);

  // Step 2: Assignment type & content
  const [mode, setMode] = useState<BroadcastMode>(initialMode);
  const [accountableId, setAccountableId] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");

  // Step 3: Timing (Urgent vs Scheduled — zero manual minutes typing!)
  const [timingMode, setTimingMode] = useState<TimingMode>("urgent");
  const [urgentPresetIdx, setUrgentPresetIdx] = useState(1); // default 4 hours
  const [scheduledDue, setScheduledDue] = useState("");
  const [scheduledPriority, setScheduledPriority] = useState("Medium");
  const [notifyTelegram, setNotifyTelegram] = useState(true);
  const [attachments, setAttachments] = useState<{ name: string; filename?: string; url: string; size?: string; is_image?: boolean }[]>([]);
  const [uploadingAtt, setUploadingAtt] = useState(false);
  const attInputRef = useRef<HTMLInputElement>(null);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleUploadBroadcastFile = async (file: File) => {
    setUploadingAtt(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("stage", "Assigned");
      const res = await api.post<{ name: string; filename?: string; url: string; size?: string; is_image?: boolean }>(
        "/tasks/attachment-upload",
        fd
      );
      if (res.data) {
        setAttachments((prev) => [...prev, res.data]);
        toast.success(`تم إرفاق "${file.name}"`);
      }
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "فشل رفع المرفق");
    } finally {
      setUploadingAtt(false);
    }
  };

  // Load company departments & branches once
  useEffect(() => {
    if (!companyId) return;
    Promise.all([
      api.get<DeptOption[]>(`/companies/${companyId}/departments`).catch(() => ({ data: [] as DeptOption[] })),
      api.get<BranchOption[]>(`/companies/${companyId}/branches`).catch(() => ({ data: [] as BranchOption[] })),
    ]).then(([dRes, bRes]) => {
      const depts = dRes.data || [];
      const brs = bRes.data || [];
      setDepartments(depts);
      setBranches(brs);
      if (depts.length > 0 && !selectedDeptId) setSelectedDeptId(depts[0].id);
      if (brs.length > 0 && !selectedBranchId) setSelectedBranchId(brs[0].id);
    });
  }, [companyId]); // eslint-disable-line react-hooks/exhaustive-deps

  // Live server-side preview of who will receive this assignment
  useEffect(() => {
    const canPreview =
      targetType === "company" ||
      (targetType === "department" && Boolean(selectedDeptId)) ||
      (targetType === "branch" && Boolean(selectedBranchId)) ||
      (targetType === "employees" && recipients.length > 0);

    if (!canPreview) {
      setPreview(null);
      return;
    }

    let cancelled = false;
    setPreviewLoading(true);
    api
      .post<PreviewData>("/tasks/broadcast/preview", {
        target_type: targetType,
        recipient_ids: targetType === "employees" ? recipients.map((r) => r.id) : [],
        department_id: targetType === "department" ? selectedDeptId : undefined,
        branch_id: targetType === "branch" ? selectedBranchId : undefined,
        company_id: companyId || undefined,
      })
      .then((res) => {
        if (!cancelled) {
          setPreview(res.data || null);
          if (res.data?.recipients?.length && !res.data.recipients.some((r) => r.id === accountableId)) {
            setAccountableId(res.data.recipients[0].id);
          }
        }
      })
      .catch(() => {
        if (!cancelled) setPreview(null);
      })
      .finally(() => {
        if (!cancelled) setPreviewLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [targetType, selectedDeptId, selectedBranchId, recipients, companyId]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) {
      setError("يرجى كتابة عنوان التكليف أو التعميم");
      return;
    }
    if (!preview || preview.count === 0) {
      setError("لا يوجد موظفون نشطون ضمن الوجهة المحددة");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const preset = URGENT_PRESETS[urgentPresetIdx] || URGENT_PRESETS[1];
      const rawDue = scheduledDue.trim();
      const hasTime = rawDue.includes("T") || rawDue.includes(":");

      const payload: Record<string, unknown> = {
        title: title.trim(),
        description: description.trim() || undefined,
        broadcast_mode: mode,
        target_type: targetType,
        recipient_ids: targetType === "employees" ? recipients.map((r) => r.id) : [],
        department_id: targetType === "department" ? selectedDeptId : undefined,
        branch_id: targetType === "branch" ? selectedBranchId : undefined,
        accountable_id: mode === "shared" ? accountableId || preview.recipients[0]?.id : undefined,
        priority: timingMode === "urgent" ? preset.priority : scheduledPriority,
        deadline_type: timingMode === "scheduled" && hasTime ? "fixed_datetime" : "duration",
        target_duration_minutes: timingMode === "urgent" ? preset.minutes : 4320,
        due_date: timingMode === "scheduled" && rawDue ? rawDue.split("T")[0].split(" ")[0] : undefined,
        deadline_at: timingMode === "scheduled" && hasTime ? rawDue : undefined,
        company_id: companyId || undefined,
        attachments: attachments.length > 0 ? attachments : undefined,
        notify_telegram: notifyTelegram,
      };

      const res = await api.post<{ broadcast_group_id: string; mode: string }>("/tasks/broadcast", payload);
      const msg = res.message || "تم تنفيذ الإسناد الجماعي بنجاح";
      toast.success(msg);
      onSuccess(msg);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "فشل تنفيذ الإسناد";
      setError(msg);
      toast.error(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {error && (
        <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 rounded-xl text-xs font-semibold">
          {error}
        </div>
      )}

      {/* STEP 1: Target Audience */}
      <div className="space-y-2.5">
        <label className="block text-xs font-bold text-[var(--text)]">1. لمن التوجيه؟ (اختيار الوجهة بضغطة واحدة)</label>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
          {[
            { id: "department" as const, label: "إدارة / قسم كامل", icon: Building2 },
            { id: "branch" as const, label: "فرع كامل", icon: MapPin },
            { id: "company" as const, label: "كامل المنشأة", icon: Globe },
            { id: "employees" as const, label: "أفراد محددون", icon: Users },
          ].map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setTargetType(id)}
              className={`flex items-center justify-center gap-1.5 px-3 py-2.5 rounded-xl border text-xs font-bold transition-all cursor-pointer ${
                targetType === id
                  ? "border-[#123D32] bg-[#123D32]/10 text-[#123D32] dark:border-emerald-500 dark:text-emerald-300 ring-1 ring-[#123D32]/30"
                  : "border-[var(--border)] bg-[var(--surface)] text-[var(--text-2)] hover:bg-[var(--surface-2)]"
              }`}
            >
              <Icon size={14} />
              <span>{label}</span>
            </button>
          ))}
        </div>

        {/* Dynamic target selector */}
        {targetType === "department" && (
          <div className="flex flex-wrap gap-1.5 pt-1">
            {departments.length === 0 ? (
              <span className="text-xs text-[var(--text-3)]">لا توجد أقسام مسجلة في هذه المنشأة</span>
            ) : (
              departments.map((d) => (
                <button
                  key={d.id}
                  type="button"
                  onClick={() => setSelectedDeptId(d.id)}
                  className={`px-3 py-1.5 rounded-full text-xs font-bold border transition cursor-pointer ${
                    selectedDeptId === d.id
                      ? "bg-[#123D32] text-white border-[#123D32]"
                      : "bg-[var(--surface-2)] text-[var(--text-2)] border-[var(--border)] hover:border-[#187A5A]"
                  }`}
                >
                  {d.department_name}
                </button>
              ))
            )}
          </div>
        )}

        {targetType === "branch" && (
          <div className="flex flex-wrap gap-1.5 pt-1">
            {branches.map((b) => (
              <button
                key={b.id}
                type="button"
                onClick={() => setSelectedBranchId(b.id)}
                className={`px-3 py-1.5 rounded-full text-xs font-bold border transition cursor-pointer ${
                  selectedBranchId === b.id
                    ? "bg-[#123D32] text-white border-[#123D32]"
                    : "bg-[var(--surface-2)] text-[var(--text-2)] border-[var(--border)] hover:border-[#187A5A]"
                }`}
              >
                {b.branch_name}
              </button>
            ))}
          </div>
        )}

        {targetType === "employees" && (
          <div className="space-y-2">
            <EmployeeCombobox
              value=""
              companyId={companyId}
              onChange={(emp) => {
                if (emp && !recipients.some((r) => r.id === emp.id)) {
                  setRecipients((prev) => [...prev, emp]);
                }
              }}
            />
            {recipients.length > 0 && (
              <div className="flex flex-wrap gap-1.5 p-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)]">
                {recipients.map((emp) => (
                  <span
                    key={emp.id}
                    className="inline-flex items-center gap-1 px-2.5 py-1 bg-[var(--surface)] border border-[var(--border)] rounded-full text-xs font-medium"
                  >
                    <span>{emp.full_name}</span>
                    <button
                      type="button"
                      onClick={() => setRecipients((prev) => prev.filter((r) => r.id !== emp.id))}
                      className="text-rose-500 font-bold px-0.5 cursor-pointer"
                    >
                      ×
                    </button>
                  </span>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Live Audience Preview Badge */}
        <div className="flex items-center justify-between px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs">
          <span className="text-[var(--text-2)] font-semibold">
            {previewLoading
              ? "جاري حساب المستلمين..."
              : preview
              ? `سيصل هذا التوجيه إلى ${preview.count} موظف نشط`
              : "اختر الوجهة لمعاينة عدد المستلمين"}
          </span>
          {preview && (
            <span className="inline-flex items-center gap-1 text-emerald-700 dark:text-emerald-300 font-bold">
              <Send size={12} />
              <span>{preview.telegram_linked_count} مرتبط بـ Telegram</span>
            </span>
          )}
        </div>
      </div>

      {/* STEP 2: Assignment Type */}
      <div className="space-y-2">
        <label className="block text-xs font-bold text-[var(--text)]">2. نوع التكليف</label>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
          {[
            {
              id: "individual" as const,
              title: "تكليف فردي مستقل",
              desc: "مهمة مستقلة لكل موظف يتابع إنجازها بنفسه",
            },
            {
              id: "shared" as const,
              title: "إسناد قِسمي مشترك",
              desc: "مهمة واحدة للقسم يستلمها أول مستجيب أو كفريق",
            },
            {
              id: "announcement" as const,
              title: "تعميم إداري / توجيه",
              desc: "إشعار رسمي بزر (تم الاطلاع والعلم) دون فتح مهمة",
            },
          ].map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setMode(opt.id)}
              className={`p-3 rounded-xl border text-right transition cursor-pointer ${
                mode === opt.id
                  ? "border-[#123D32] bg-[#123D32]/5 text-[#123D32] dark:border-emerald-500 dark:text-emerald-300 ring-1 ring-[#123D32]/30"
                  : "border-[var(--border)] bg-[var(--surface)] text-[var(--text-2)] hover:bg-[var(--surface-2)]"
              }`}
            >
              <div className="font-bold text-xs mb-0.5">{opt.title}</div>
              <div className="text-[11px] text-[var(--text-3)]">{opt.desc}</div>
            </button>
          ))}
        </div>
      </div>

      {/* Shared accountable owner picker */}
      {mode === "shared" && preview && preview.recipients.length > 0 && (
        <div>
          <label className="block text-xs font-bold text-[var(--text-2)] mb-1">
            المسؤول الافتراضي (ويمكن لأي عضو في القسم استلام المهمة من Telegram):
          </label>
          <select
            value={accountableId || preview.recipients[0].id}
            onChange={(e) => setAccountableId(e.target.value)}
            className="w-full px-3 py-2 text-xs rounded-xl border border-[var(--border)] bg-[var(--surface-2)] outline-none focus:border-[#187A5A]"
          >
            {preview.recipients.map((r) => (
              <option key={r.id} value={r.id}>
                {r.full_name} {r.job_title ? `(${r.job_title})` : ""}
              </option>
            ))}
          </select>
        </div>
      )}

      {/* Title & Description */}
      <div className="space-y-2.5">
        <div>
          <label className="block text-xs font-bold text-[var(--text-2)] mb-1">
            {mode === "announcement" ? "عنوان التعميم الإداري *" : "عنوان التكليف *"}
          </label>
          <input
            type="text"
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder={
              mode === "announcement"
                ? "مثال: تعميم بموعد الصيانة الدورية للأنظمة"
                : "مثال: تحديث أجهزة قسم تقنية المعلومات"
            }
            className="w-full px-3 py-2 text-sm rounded-xl border border-[var(--border)] bg-[var(--surface)] outline-none focus:border-[#187A5A]"
          />
        </div>
        <div>
          <label className="block text-xs font-bold text-[var(--text-2)] mb-1">التفاصيل والتوجيهات</label>
          <textarea
            rows={2}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="اكتب التفاصيل المختصرة والواضحة للموظفين..."
            className="w-full px-3 py-2 text-sm rounded-xl border border-[var(--border)] bg-[var(--surface)] outline-none focus:border-[#187A5A]"
          />
        </div>
      </div>

      {/* STEP 3: Timing Policy (Urgent vs Scheduled) */}
      {mode !== "announcement" && (
        <div className="space-y-2.5 p-3.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)]">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-bold text-[var(--text)]">3. متى التنفيذ؟</span>
            <div className="inline-flex rounded-xl bg-[var(--surface)] p-0.5 border border-[var(--border)]">
              <button
                type="button"
                onClick={() => setTimingMode("urgent")}
                className={`inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer ${
                  timingMode === "urgent" ? "bg-rose-600 text-white" : "text-[var(--text-2)]"
                }`}
              >
                <Zap size={13} />
                <span>إسناد طارئ</span>
              </button>
              <button
                type="button"
                onClick={() => setTimingMode("scheduled")}
                className={`inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer ${
                  timingMode === "scheduled" ? "bg-[#123D32] text-white" : "text-[var(--text-2)]"
                }`}
              >
                <CalendarDays size={13} />
                <span>إسناد مؤرخ</span>
              </button>
            </div>
          </div>

          {timingMode === "urgent" ? (
            <div className="flex flex-wrap gap-2">
              {URGENT_PRESETS.map((p, idx) => (
                <button
                  key={p.label}
                  type="button"
                  onClick={() => setUrgentPresetIdx(idx)}
                  className={`px-3 py-1.5 rounded-xl text-xs font-bold border transition cursor-pointer ${
                    urgentPresetIdx === idx
                      ? "bg-rose-50 border-rose-500 text-rose-700 dark:bg-rose-950/40 dark:text-rose-300"
                      : "bg-[var(--surface)] border-[var(--border)] text-[var(--text-2)]"
                  }`}
                >
                  {p.label}
                </button>
              ))}
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <RelativeScheduler value={scheduledDue} onChange={setScheduledDue} />
              <div>
                <label className="block text-xs font-bold text-[var(--text-2)] mb-1">مستوى الأولوية</label>
                <select
                  value={scheduledPriority}
                  onChange={(e) => setScheduledPriority(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-xl border border-[var(--border)] bg-[var(--surface)] outline-none focus:border-[#187A5A]"
                >
                  <option value="High">مرتفع</option>
                  <option value="Medium">متوسط</option>
                  <option value="Low">منخفض</option>
                </select>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Attachments Picker */}
      <div className="p-3 rounded-xl border border-dashed border-[var(--border)] bg-[var(--surface-2)]/60 space-y-2">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-bold text-[var(--text)] flex items-center gap-1.5">
            <Paperclip size={13} />
            <span>المرفقات والصور (تُرسل تلقائياً عبر المنصة و Telegram)</span>
          </span>
          <input
            ref={attInputRef}
            type="file"
            accept="image/*,.pdf,.doc,.docx,.xls,.xlsx,.csv,.txt,.zip"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) void handleUploadBroadcastFile(f);
              e.target.value = "";
            }}
          />
          <button
            type="button"
            disabled={uploadingAtt}
            onClick={() => attInputRef.current?.click()}
            className="px-3 py-1.5 rounded-lg text-xs font-bold bg-[var(--surface)] border border-[var(--border)] hover:border-[#187A5A] text-[var(--text)] cursor-pointer disabled:opacity-50"
          >
            {uploadingAtt ? "جاري الرفع..." : "+ إرفاق صورة / ملف"}
          </button>
        </div>
        {attachments.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {attachments.map((att, idx) => (
              <span
                key={`${att.url}-${idx}`}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-xs font-medium"
              >
                <span className="truncate max-w-[180px]">{att.name}</span>
                <button
                  type="button"
                  onClick={() => setAttachments((prev) => prev.filter((_, i) => i !== idx))}
                  className="text-rose-500 font-bold cursor-pointer"
                >
                  ×
                </button>
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Telegram Toggle */}
      <label className="flex items-center gap-2 p-3 bg-[var(--surface-2)] rounded-xl border border-[var(--border)] cursor-pointer text-xs">
        <input
          type="checkbox"
          checked={notifyTelegram}
          onChange={(e) => setNotifyTelegram(e.target.checked)}
          className="w-4 h-4 rounded text-[#123D32] focus:ring-[#187A5A]"
        />
        <span className="font-semibold text-[var(--text-2)]">
          إرسال إشعار فوري عبر Telegram بأزرار تفاعلية لجميع الموظفين المرتبطين
        </span>
      </label>

      {/* Actions */}
      <div className="flex items-center justify-end gap-2 pt-3 border-t border-[var(--border)]">
        <button
          type="button"
          onClick={onCancel}
          className="px-4 py-2 text-xs font-semibold text-[var(--text-2)] hover:bg-[var(--surface-2)] rounded-xl cursor-pointer"
        >
          إلغاء
        </button>
        <button
          type="submit"
          disabled={submitting || !preview || preview.count === 0}
          className="px-5 py-2 text-xs font-bold text-white bg-[#123D32] hover:bg-[#187A5A] disabled:opacity-50 rounded-xl shadow-xs flex items-center gap-2 cursor-pointer transition-colors"
        >
          {submitting && <span className="animate-spin w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full" />}
          <span>
            {submitting
              ? "جاري الإرسال..."
              : `إرسال (${preview?.count ?? 0} موظف)`}
          </span>
        </button>
      </div>
    </form>
  );
}
