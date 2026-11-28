/**
 * ==============================================================================
 * Investor Gate OS (IGOS) - Technical Operations Platform
 * Original Developer: Moataz Qasem (2026)
 * Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
 * ==============================================================================
 */

"use client";

import React, { useEffect, useState } from "react";
import Modal from "@/components/ui/Modal";
import { Zap, AlertTriangle, Send, ShieldAlert, Copy } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useToast } from "@/context/ToastContext";
import VoiceTaskRecorder, { type VoiceRecordingResult } from "@/components/tasks/VoiceTaskRecorder";

interface DuplicateMatch {
  id: string;
  ticket_number: string;
  issue_title: string;
  status: string;
}

interface QuickTicketModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
}

const REQUEST_TYPES = [
  { value: "Incident", label: "عطل تقني (Incident)" },
  { value: "ServiceRequest", label: "طلب خدمة (Service Request)" },
  { value: "AccessRequest", label: "طلب صلاحيات / حساب (Access)" },
  { value: "AssetRequest", label: "طلب أجهزة وأصول (Asset)" },
  { value: "SoftwareRequest", label: "طلب برامج وتراخيص (Software)" },
  { value: "TechnicalInquiry", label: "استفسار تقني (Inquiry)" },
  { value: "ChangeRequest", label: "طلب تغيير (Change)" },
  { value: "SecurityIncident", label: "بلاغ أمني عاجل (Security)" },
  { value: "InfrastructureRequest", label: "أنظمة وبنية تحتية (Infra)" },
];

const SOURCE_CHANNELS = [
  { value: "Portal", label: "بوابة الخدمة الذاتية (Portal)" },
  { value: "Phone", label: "الهاتف (Phone)" },
  { value: "Email", label: "البريد الإلكتروني (Email)" },
  { value: "WalkIn", label: "تواصل مباشر (Walk-in)" },
  { value: "Telegram", label: "قنوات التواصل / Telegram" },
  { value: "Monitoring", label: "أنظمة المراقبة (Monitoring)" },
  { value: "ManagementAssignment", label: "تكليف إداري (Management)" },
  { value: "Other", label: "قناة معتمدة أخرى" },
];

export default function QuickTicketModal({
  isOpen,
  onClose,
  onSuccess,
}: QuickTicketModalProps) {
  const { currentCompany } = useAuth();
  const toast = useToast();

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [ticketType, setTicketType] = useState("Incident");
  const [sourceChannel, setSourceChannel] = useState("Portal");
  const [category, setCategory] = useState("Hardware");
  const [priority, setPriority] = useState("High");
  const [relatedService, setRelatedService] = useState("");
  const [requesterVerified, setRequesterVerified] = useState(false);
  const [isEmergency, setIsEmergency] = useState(false);
  const [emergencyJustification, setEmergencyJustification] = useState("");
  const [preTicketActions, setPreTicketActions] = useState("");
  const [previousTicketId, setPreviousTicketId] = useState("");
  const [duplicates, setDuplicates] = useState<DuplicateMatch[]>([]);
  const [voiceResult, setVoiceResult] = useState<VoiceRecordingResult | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const isSensitiveRequest = ticketType === "AccessRequest" || ticketType === "SecurityIncident";

  // Policy IT-SD-POL-001 (Section 5.6): Check for duplicate open tickets before creating
  useEffect(() => {
    if (!isOpen || title.trim().length < 4) {
      setDuplicates([]);
      return;
    }
    const timer = window.setTimeout(() => {
      api
        .get<DuplicateMatch[]>(`/tickets/check-duplicates?q=${encodeURIComponent(title.trim())}`)
        .then((res) => setDuplicates(res.data || []))
        .catch(() => setDuplicates([]));
    }, 350);
    return () => window.clearTimeout(timer);
  }, [title, isOpen]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) {
      toast.error("يرجى إدخال عنوان واضح للطلب وفق سياسة IT-SD-POL-001");
      return;
    }
    if (isEmergency && !emergencyJustification.trim()) {
      toast.error("يرجى توثيق سبب التدخل الطارئ المسبق (قسم 8.1)");
      return;
    }

    try {
      setSubmitting(true);
      let voiceUrl: string | null = null;
      if (voiceResult?.blob) {
        const voiceFormData = new FormData();
        voiceFormData.append("file", voiceResult.blob, "quick_ticket_voice.webm");
        const uploadRes = await fetch("/api/v1/tickets/voice/upload", {
          method: "POST",
          body: voiceFormData,
          headers: {
            Authorization: `Bearer ${localStorage.getItem("token") || ""}`,
          },
        });
        if (uploadRes.ok) {
          const upJson = await uploadRes.json();
          voiceUrl = upJson.data?.voice_note_url || null;
        }
      }

      const res = await api.post<{ ticket_number?: string }>("/tickets", {
        company_id: currentCompany?.id,
        issue_title: title.trim(),
        issue_description: description.trim() || title.trim(),
        category,
        priority: ticketType === "SecurityIncident" ? "Critical" : priority,
        ticket_type: ticketType,
        source_channel: sourceChannel,
        related_service: relatedService.trim() || undefined,
        previous_ticket_id: previousTicketId || undefined,
        requester_verified: requesterVerified,
        is_emergency: isEmergency,
        emergency_justification: isEmergency ? emergencyJustification.trim() : undefined,
        pre_ticket_actions: isEmergency && preTicketActions.trim() ? preTicketActions.trim() : undefined,
        tier: "L1",
        voice_note_url: voiceUrl,
      });

      const tNum = res.data?.ticket_number || "";
      toast.success(
        tNum
          ? `تم تسجيل التذكرة رسمياً برقم ${tNum} وإشعار مقدم الطلب بنجاح`
          : "تم تسجيل التذكرة بنجاح وفق سياسة IT-SD-POL-001"
      );
      setTitle("");
      setDescription("");
      setRelatedService("");
      setRequesterVerified(false);
      setIsEmergency(false);
      setEmergencyJustification("");
      setPreTicketActions("");
      setPreviousTicketId("");
      setDuplicates([]);
      setVoiceResult(null);
      onSuccess();
      onClose();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "فشل تسجيل التذكرة");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="تسجيل طلب / تذكرة تقنية (IT-SD-POL-001)"
      maxWidth="max-w-xl"
    >
      <form onSubmit={handleSubmit} className="space-y-3.5 text-right">
        <div className="bg-[#123D32]/5 border border-[#123D32]/20 rounded-xl p-2.5 flex items-center justify-between gap-2 text-[11px]">
          <span className="font-bold text-[#123D32] dark:text-emerald-300 flex items-center gap-1.5">
            <Zap className="w-3.5 h-3.5 shrink-0" />
            <span>سجل رسمي برقم تذكرة فريد (Ticket ID) وإشعار فوري لمقدم الطلب</span>
          </span>
          <span className="font-mono text-[10px] px-2 py-0.5 rounded bg-[var(--surface)] border border-[var(--border)]">
            IT-SD-POL-001
          </span>
        </div>

        {/* Subject */}
        <div className="space-y-1">
          <label className="text-xs font-bold text-foreground">
            عنوان الطلب / المشكلة بوضوح <span className="text-rose-500">*</span>
          </label>
          <input
            type="text"
            required
            placeholder="مثال: تعذر تشغيل جهاز الموظف في فرع الرياض / طلب صلاحية نظام ERP"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="w-full px-3 py-2 text-xs rounded-xl bg-background border border-border focus:ring-2 focus:ring-primary/20 outline-none"
          />
        </div>

        {/* Duplicate Warning Banner (Section 5.6) */}
        {duplicates.length > 0 && (
          <div className="p-2.5 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 space-y-1.5 text-xs">
            <div className="font-bold text-amber-800 dark:text-amber-300 flex items-center gap-1.5">
              <Copy className="w-3.5 h-3.5" />
              <span>تنبيه: توجد تذاكر مفتوحة مشابهة (تحقق قبل إنشاء تذكرة مكررة):</span>
            </div>
            <div className="space-y-1">
              {duplicates.map((d) => (
                <label key={d.id} className="flex items-center justify-between gap-2 text-[11px] cursor-pointer">
                  <span className="truncate">
                    <strong className="font-mono">{d.ticket_number}</strong> — {d.issue_title} ({d.status})
                  </span>
                  <button
                    type="button"
                    onClick={() => setPreviousTicketId(previousTicketId === d.id ? "" : d.id)}
                    className={`px-2 py-0.5 rounded text-[10px] font-bold border shrink-0 cursor-pointer ${
                      previousTicketId === d.id
                        ? "bg-[#123D32] text-white border-[#123D32]"
                        : "bg-white dark:bg-slate-900 border-amber-300 text-amber-800"
                    }`}
                  >
                    {previousTicketId === d.id ? "✓ مرتبطة كتذكرة سابقة" : "ربط كتذكرة سابقة"}
                  </button>
                </label>
              ))}
            </div>
          </div>
        )}

        {/* Request Type & Source Channel (Section 6) */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div className="space-y-1">
            <label className="text-xs font-bold text-foreground">نوع الطلب (Request Type)</label>
            <select
              value={ticketType}
              onChange={(e) => setTicketType(e.target.value)}
              className="w-full px-3 py-2 text-xs rounded-xl bg-background border border-border outline-none"
            >
              {REQUEST_TYPES.map((rt) => (
                <option key={rt.value} value={rt.value}>
                  {rt.label}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1">
            <label className="text-xs font-bold text-foreground">قناة الاستقبال (Source Channel)</label>
            <select
              value={sourceChannel}
              onChange={(e) => setSourceChannel(e.target.value)}
              className="w-full px-3 py-2 text-xs rounded-xl bg-background border border-border outline-none"
            >
              {SOURCE_CHANNELS.map((ch) => (
                <option key={ch.value} value={ch.value}>
                  {ch.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Category, Priority & Related Service */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
          <div className="space-y-1">
            <label className="text-xs font-bold text-foreground">التصنيف الفني</label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full px-2.5 py-2 text-xs rounded-xl bg-background border border-border outline-none"
            >
              <option value="Hardware">أجهزة وعتاد</option>
              <option value="Network">شبكة واتصال</option>
              <option value="Software">أنظمة وبرامج</option>
              <option value="Access">صلاحيات وأمان</option>
              <option value="Email">البريد الإلكتروني</option>
              <option value="Other">أخرى</option>
            </select>
          </div>

          <div className="space-y-1">
            <label className="text-xs font-bold text-foreground">الأولوية</label>
            <select
              value={ticketType === "SecurityIncident" ? "Critical" : priority}
              disabled={ticketType === "SecurityIncident"}
              onChange={(e) => setPriority(e.target.value)}
              className="w-full px-2.5 py-2 text-xs rounded-xl bg-background border border-border outline-none font-bold"
            >
              <option value="Critical">حرج جداً (P1)</option>
              <option value="Urgent">عاجل (P2)</option>
              <option value="High">مرتفع (P2)</option>
              <option value="Medium">متوسط (P3)</option>
              <option value="Low">منخفض (P4)</option>
            </select>
          </div>

          <div className="space-y-1">
            <label className="text-xs font-bold text-foreground">الخدمة / النظام المتأثر</label>
            <input
              type="text"
              placeholder="مثال: ERP، البريد، VPN..."
              value={relatedService}
              onChange={(e) => setRelatedService(e.target.value)}
              className="w-full px-2.5 py-2 text-xs rounded-xl bg-background border border-border outline-none"
            />
          </div>
        </div>

        {/* Security & Identity Verification Banner (Sections 5.4 & 8.2) */}
        {isSensitiveRequest && (
          <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-800 space-y-2 text-xs">
            <div className="font-bold text-rose-800 dark:text-rose-300 flex items-center gap-1.5">
              <ShieldAlert className="w-4 h-4 shrink-0" />
              <span>
                {ticketType === "SecurityIncident"
                  ? "بلاغ أمني (قسم 8.2): سيتم تقييد الاطلاع ورفع الأولوية إلى حرج تلقائياً دون تأخير الاحتواء."
                  : "طلب صلاحيات / حساب حساس (قسم 5.4): يلزم التحقق من هوية مقدم الطلب قبل التنفيذ."}
              </span>
            </div>
            <label className="flex items-center gap-2 cursor-pointer text-rose-900 dark:text-rose-200 font-semibold">
              <input
                type="checkbox"
                checked={requesterVerified}
                onChange={(e) => setRequesterVerified(e.target.checked)}
                className="w-4 h-4 rounded text-rose-600"
              />
              <span>تم التحقق من هوية مقدم الطلب عبر القنوات المعتمدة</span>
            </label>
          </div>
        )}

        {/* Description */}
        <div className="space-y-1">
          <label className="text-xs font-bold text-foreground">وصف الطلب والأثر التشغيلي</label>
          <textarea
            rows={2}
            placeholder="المشكلة، وقت بدايتها، رسالة الخطأ، والإجراءات السابقة إن وجدت..."
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="w-full px-3 py-2 text-xs rounded-xl bg-background border border-border outline-none"
          />
        </div>

        {/* Emergency Retroactive Intake Toggle (Section 8.1) */}
        <div className="p-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] space-y-2">
          <label className="flex items-center gap-2 text-xs font-bold text-foreground cursor-pointer">
            <input
              type="checkbox"
              checked={isEmergency}
              onChange={(e) => setIsEmergency(e.target.checked)}
              className="w-4 h-4 rounded text-amber-600"
            />
            <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
            <span>حالة طارئة تم التدخل فيها قبل التسجيل (قسم 8.1)</span>
          </label>
          {isEmergency && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
              <input
                type="text"
                required={isEmergency}
                placeholder="سبب عدم التسجيل المسبق *"
                value={emergencyJustification}
                onChange={(e) => setEmergencyJustification(e.target.value)}
                className="w-full px-2.5 py-1.5 text-xs rounded-lg bg-background border border-border outline-none"
              />
              <input
                type="text"
                placeholder="الإجراءات الفنية المنفذة قبل التسجيل"
                value={preTicketActions}
                onChange={(e) => setPreTicketActions(e.target.value)}
                className="w-full px-2.5 py-1.5 text-xs rounded-lg bg-background border border-border outline-none"
              />
            </div>
          )}
        </div>

        <div>
          <label className="text-xs font-bold text-foreground mb-1 block">
            أو إرفاق تسجيل صوتي مباشر:
          </label>
          <VoiceTaskRecorder onRecordingComplete={(r) => setVoiceResult(r)} />
        </div>

        <div className="pt-3 border-t border-border/60 flex items-center justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 text-xs font-bold rounded-xl border border-border hover:bg-muted text-muted-foreground transition cursor-pointer"
          >
            إلغاء
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="flex items-center gap-1.5 px-5 py-2 text-xs font-black bg-[#123D32] hover:bg-[#187A5A] text-white rounded-xl shadow-md transition disabled:opacity-50 cursor-pointer"
          >
            <Send className="w-3.5 h-3.5" />
            {submitting ? "جاري التسجيل..." : "تسجيل التذكرة الرسمية"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
