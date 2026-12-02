"use client";
/**
 * ==============================================================================
 * Investor Gate OS (IGOS) - Technical Operations Platform
 * Original Developer: Moataz Qasem (2026)
 * Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
 * ==============================================================================
 */

import React, { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import DashboardLayout from "@/components/layout/DashboardLayout";
import { PageHeader } from "@/components/ui/PageHeader";
import { TableSkeleton } from "@/components/ui/TableSkeleton";
import { EmptyState } from "@/components/ui/EmptyState";
import Modal from "@/components/ui/Modal";
import { PriorityBadge } from "@/components/ui/Badge";
import { EntityChip } from "@/components/ui/EntityChip";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useToast } from "@/context/ToastContext";
import {
  CheckCircle2,
  Clock,
  FilePlus2,
  Inbox,
  RotateCcw,
  Search,
  Send,
  ShieldAlert,
  XCircle,
  ArrowUpRight,
} from "lucide-react";

interface OperationalRequestItem {
  id: string;
  request_number: string;
  request_type: string;
  request_type_label: string;
  title: string;
  reason: string;
  priority: string;
  status: string;
  requester_id: string;
  requester_name: string;
  recipient_id?: string | null;
  recipient_name?: string | null;
  decided_by_name?: string | null;
  target_task_id?: string | null;
  payload: Record<string, unknown>;
  decision_notes?: string | null;
  decided_at?: string | null;
  escalation_level: number;
  can_decide: boolean;
  can_resubmit: boolean;
  created_at?: string | null;
}

interface RequestsResponse {
  can_approve: boolean;
  counts: {
    my_requests: number;
    pending_my_action: number;
    awaiting_approval: number;
    rejected_returned: number;
    history: number;
    total: number;
  };
  request_types: Record<string, string>;
  items: OperationalRequestItem[];
}

type TabKey =
  | "my_requests"
  | "pending_my_action"
  | "awaiting_approval"
  | "rejected_returned"
  | "history";

const STATUS_STYLE: Record<string, { label: string; cls: string }> = {
  Pending: {
    label: "بانتظار الاعتماد",
    cls: "bg-amber-100 text-amber-800 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800",
  },
  "Needs Info": {
    label: "بانتظار استكمال",
    cls: "bg-blue-100 text-blue-800 border-blue-200 dark:bg-blue-950/40 dark:text-blue-300 dark:border-blue-800",
  },
  Returned: {
    label: "معاد للاستكمال",
    cls: "bg-indigo-100 text-indigo-800 border-indigo-200 dark:bg-indigo-950/40 dark:text-indigo-300 dark:border-indigo-800",
  },
  Approved: {
    label: "معتمد",
    cls: "bg-emerald-100 text-emerald-800 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800",
  },
  Rejected: {
    label: "مرفوض",
    cls: "bg-rose-100 text-rose-800 border-rose-200 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-800",
  },
  Escalated: {
    label: "مُصعّد",
    cls: "bg-purple-100 text-purple-800 border-purple-200 dark:bg-purple-950/40 dark:text-purple-300 dark:border-purple-800",
  },
  Cancelled: {
    label: "ملغي",
    cls: "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700",
  },
};

const DEFAULT_TYPES: Record<string, string> = {
  deadline_extension: "طلب تمديد موعد",
  reassignment: "طلب إعادة إسناد",
  assistance: "طلب مساندة / متعاون",
  priority_conflict: "بلاغ تعارض أولويات",
  scope_change: "طلب تغيير نطاق",
  asset_request: "طلب أصل / استبدال / صيانة",
  access_request: "طلب صلاحية / وصول",
  appeal: "طلب مراجعة إدارية / تظلم",
  policy_exception: "طلب استثناء من سياسة",
};

export default function UnifiedRequestCenterPage() {
  const { currentCompany } = useAuth();
  const toast = useToast();

  const [tab, setTab] = useState<TabKey>(() => {
    if (typeof window !== "undefined") {
      const saved = window.sessionStorage.getItem("igos_requests_tab") as TabKey | null;
      if (saved) return saved;
    }
    return "my_requests";
  });
  const [typeFilter, setTypeFilter] = useState(() => {
    if (typeof window !== "undefined") {
      return window.sessionStorage.getItem("igos_requests_type") || "";
    }
    return "";
  });

  useEffect(() => {
    if (typeof window !== "undefined") {
      window.sessionStorage.setItem("igos_requests_tab", tab);
      window.sessionStorage.setItem("igos_requests_type", typeFilter);
    }
  }, [tab, typeFilter]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [data, setData] = useState<RequestsResponse | null>(null);

  // Create modal
  const [createOpen, setCreateOpen] = useState(false);
  const [submittingCreate, setSubmittingCreate] = useState(false);
  const [newType, setNewType] = useState("deadline_extension");
  const [newTitle, setNewTitle] = useState("");
  const [newReason, setNewReason] = useState("");
  const [newPriority, setNewPriority] = useState("Medium");
  const [proposedDueDate, setProposedDueDate] = useState("");
  const [targetModuleOrSystem, setTargetModuleOrSystem] = useState("");

  // Decision modal
  const [decisionItem, setDecisionItem] = useState<OperationalRequestItem | null>(null);
  const [decisionAction, setDecisionAction] = useState<"Approved" | "Returned" | "Rejected" | "Escalated">("Approved");
  const [decisionNotes, setDecisionNotes] = useState("");
  const [submittingDecision, setSubmittingDecision] = useState(false);

  // Resubmit modal
  const [resubmitItem, setResubmitItem] = useState<OperationalRequestItem | null>(null);
  const [resubmitReason, setResubmitReason] = useState("");
  const [submittingResubmit, setSubmittingResubmit] = useState(false);

  const loadRequests = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, string> = { tab };
      if (typeFilter) params.request_type = typeFilter;
      if (search.trim()) params.search = search.trim();
      const res = await api.get<RequestsResponse>("/requests", { params });
      setData(res.data);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "تعذر تحميل مركز الطلبات");
    } finally {
      setLoading(false);
    }
  }, [tab, typeFilter, search, toast]);

  useEffect(() => {
    void loadRequests();
  }, [loadRequests, currentCompany]);

  const handleCreateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim() || !newReason.trim()) {
      toast.error("يرجى إدخال عنوان الطلب والسبب التفصيلي");
      return;
    }
    setSubmittingCreate(true);
    try {
      const payload: Record<string, unknown> = {};
      if (newType === "deadline_extension" && proposedDueDate) {
        payload.proposed_due_date = proposedDueDate;
      }
      if ((newType === "access_request" || newType === "asset_request") && targetModuleOrSystem.trim()) {
        payload.target_resource = targetModuleOrSystem.trim();
      }
      await api.post("/requests", {
        request_type: newType,
        title: newTitle.trim(),
        reason: newReason.trim(),
        priority: newPriority,
        payload,
      });
      toast.success("تم إرسال الطلب وتوثيقه بنجاح");
      setCreateOpen(false);
      setNewTitle("");
      setNewReason("");
      setProposedDueDate("");
      setTargetModuleOrSystem("");
      setTab("my_requests");
      await loadRequests();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "تعذر إنشاء الطلب");
    } finally {
      setSubmittingCreate(false);
    }
  };

  const handleDecisionSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!decisionItem) return;
    if ((decisionAction === "Rejected" || decisionAction === "Returned") && !decisionNotes.trim()) {
      toast.error("يجب كتابة السبب عند الرفض أو الإعادة للاستكمال");
      return;
    }
    setSubmittingDecision(true);
    try {
      await api.post(`/requests/${decisionItem.id}/decide`, {
        decision: decisionAction,
        decision_notes: decisionNotes.trim() || undefined,
      });
      toast.success("تم تسجيل القرار على الطلب بنجاح");
      setDecisionItem(null);
      setDecisionNotes("");
      await loadRequests();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "تعذر تنفيذ القرار");
    } finally {
      setSubmittingDecision(false);
    }
  };

  const handleResubmitSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resubmitItem || !resubmitReason.trim()) return;
    setSubmittingResubmit(true);
    try {
      await api.post(`/requests/${resubmitItem.id}/resubmit`, {
        reason: resubmitReason.trim(),
      });
      toast.success("تمت إعادة إرسال الطلب للمراجعة");
      setResubmitItem(null);
      setResubmitReason("");
      await loadRequests();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "تعذر إعادة إرسال الطلب");
    } finally {
      setSubmittingResubmit(false);
    }
  };

  const requestTypes = data?.request_types || DEFAULT_TYPES;
  const counts = data?.counts || {
    my_requests: 0,
    pending_my_action: 0,
    awaiting_approval: 0,
    rejected_returned: 0,
    history: 0,
    total: 0,
  };

  const allTabs: { key: TabKey; label: string; count: number; icon: React.ReactNode; hidden?: boolean }[] = [
    { key: "my_requests", label: "طلباتي", count: counts.my_requests, icon: <Inbox size={14} /> },
    { key: "pending_my_action", label: "بانتظار إجراء مني", count: counts.pending_my_action, icon: <Clock size={14} /> },
    {
      key: "awaiting_approval",
      label: "بانتظار الاعتماد",
      count: counts.awaiting_approval,
      icon: <CheckCircle2 size={14} />,
      hidden: Boolean(data && !data.can_approve && counts.awaiting_approval === 0),
    },
    { key: "rejected_returned", label: "المرفوضة / المعادة", count: counts.rejected_returned, icon: <RotateCcw size={14} /> },
    { key: "history", label: "السجل", count: counts.history, icon: <ShieldAlert size={14} /> },
  ];
  const tabs = allTabs.filter((t) => !t.hidden);

  return (
    <DashboardLayout>
      <div className="space-y-4">
        <PageHeader
          title="مركز الطلبات الموحد"
          description="بوابة موحدة لجميع طلبات التمديد، إعادة الإسناد، المساندة، تعارض الأولويات، الصلاحيات، الأصول، والمراجعة الإدارية"
          actions={
            <div className="flex flex-wrap items-center gap-2">
              {data?.can_approve && (
                <Link
                  href="/approvals"
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] hover:border-[#187A5A] text-[var(--text)] text-xs font-bold transition"
                >
                  <ArrowUpRight size={14} />
                  <span>اعتمادات الشراء والموازنة</span>
                </Link>
              )}
              <button
                type="button"
                onClick={() => setCreateOpen(true)}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#123D32] hover:bg-[#187A5A] text-white text-sm font-bold transition cursor-pointer shadow-sm"
              >
                <FilePlus2 size={16} />
                <span>تقديم طلب جديد</span>
              </button>
            </div>
          }
        />

        {/* Tabs */}
        <div className="flex flex-wrap items-center gap-2 border-b border-[var(--border)] pb-2">
          {tabs.map((t) => {
            const active = tab === t.key;
            return (
              <button
                key={t.key}
                type="button"
                onClick={() => setTab(t.key)}
                className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-bold transition cursor-pointer ${
                  active
                    ? "bg-[#123D32] text-white shadow-sm"
                    : "bg-[var(--surface)] text-[var(--text-2)] border border-[var(--border)] hover:border-[#187A5A]"
                }`}
              >
                {t.icon}
                <span>{t.label}</span>
                <span
                  className={`px-1.5 py-0.5 rounded-md text-[11px] ${
                    active ? "bg-white/20 text-white" : "bg-[var(--surface-2)] text-[var(--text)]"
                  }`}
                >
                  {t.count}
                </span>
              </button>
            );
          })}
        </div>

        {/* Filters */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="relative flex-1 min-w-[220px] max-w-md">
            <Search size={15} className="absolute right-3 top-1/2 -translate-y-1/2 text-[var(--text-3)]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="بحث برقم الطلب أو العنوان أو السبب..."
              className="w-full pr-9 pl-3 py-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] text-sm text-[var(--text)] outline-none focus:border-[#187A5A]"
            />
          </div>
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="px-3 py-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] text-sm text-[var(--text)] outline-none focus:border-[#187A5A]"
          >
            <option value="">جميع أنواع الطلبات</option>
            {Object.entries(requestTypes).map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </select>
        </div>

        {/* List */}
        {loading ? (
          <TableSkeleton rows={5} />
        ) : !data || data.items.length === 0 ? (
          <EmptyState
            title="لا توجد طلبات في هذا التبويب"
            description="يمكنك تقديم طلب جديد من الزر أعلاه أو التبديل بين التبويبات لمتابعة الطلبات الأخرى."
          />
        ) : (
          <div className="grid grid-cols-1 gap-3">
            {data.items.map((item) => {
              const st = STATUS_STYLE[item.status] || {
                label: item.status,
                cls: "bg-slate-100 text-slate-700 border-slate-200",
              };
              return (
                <div
                  key={item.id}
                  className="igos-card-interactive p-4 rounded-2xl border border-[var(--border)] bg-[var(--surface)] shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4"
                >
                  <div className="space-y-1.5 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-xs font-mono font-bold px-2 py-0.5 rounded-md bg-[var(--surface-2)] text-[var(--text-2)]">
                        {item.request_number}
                      </span>
                      <span className="text-xs font-bold px-2.5 py-0.5 rounded-full bg-[#123D32]/10 text-[#123D32] dark:bg-[#187A5A]/20 dark:text-emerald-300">
                        {item.request_type_label}
                      </span>
                      <span className={`text-xs font-bold px-2.5 py-0.5 rounded-full border ${st.cls}`}>
                        {st.label}
                        {item.escalation_level > 0 ? ` (L${item.escalation_level})` : ""}
                      </span>
                      <PriorityBadge priority={item.priority} />
                    </div>

                    <h3 className="text-sm font-bold text-[var(--text)]">{item.title}</h3>
                    <p className="text-xs text-[var(--text-2)] leading-relaxed">{item.reason}</p>

                    <div className="flex flex-wrap items-center gap-4 text-[11px] text-[var(--text-3)] pt-1">
                      <span>مقدم الطلب: <strong className="text-[var(--text)]">{item.requester_name}</strong></span>
                      {item.recipient_name && (
                        <span>المستلم: <strong className="text-[var(--text)]">{item.recipient_name}</strong></span>
                      )}
                      {item.decided_by_name && (
                        <span>صاحب القرار: <strong className="text-[var(--text)]">{item.decided_by_name}</strong></span>
                      )}
                      {typeof item.payload?.proposed_due_date === "string" && (
                        <span>الموعد المقترح: <strong className="text-[var(--text)]">{item.payload.proposed_due_date}</strong></span>
                      )}
                      {item.target_task_id && (
                        <EntityChip
                          kind="task"
                          code={`TASK-${item.target_task_id.slice(0, 6).toUpperCase()}`}
                          label="المهمة المرتبطة"
                          subtitle="فتح صفحة المهام لمعاينة تفاصيل المهمة المرتبطة بهذا الطلب"
                          href="/tasks"
                        />
                      )}
                    </div>

                    {item.decision_notes && (
                      <div className="mt-2 p-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs text-[var(--text)]">
                        <span className="font-bold text-[var(--text-2)]">ملاحظة القرار: </span>
                        {item.decision_notes}
                      </div>
                    )}
                  </div>

                  {/* Contextual Actions */}
                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    {item.can_decide && (
                      <>
                        <button
                          type="button"
                          onClick={() => {
                            setDecisionItem(item);
                            setDecisionAction("Approved");
                            setDecisionNotes("");
                          }}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold cursor-pointer"
                        >
                          <CheckCircle2 size={14} />
                          <span>اعتماد</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setDecisionItem(item);
                            setDecisionAction("Returned");
                            setDecisionNotes("");
                          }}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-indigo-300 bg-indigo-50 text-indigo-800 dark:bg-indigo-950/40 dark:text-indigo-300 text-xs font-bold cursor-pointer"
                        >
                          <RotateCcw size={14} />
                          <span>إعادة</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setDecisionItem(item);
                            setDecisionAction("Rejected");
                            setDecisionNotes("");
                          }}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-rose-300 bg-rose-50 text-rose-700 dark:bg-rose-950/40 dark:text-rose-300 text-xs font-bold cursor-pointer"
                        >
                          <XCircle size={14} />
                          <span>رفض</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setDecisionItem(item);
                            setDecisionAction("Escalated");
                            setDecisionNotes("");
                          }}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-purple-300 bg-purple-50 text-purple-800 dark:bg-purple-950/40 dark:text-purple-300 text-xs font-bold cursor-pointer"
                        >
                          <ArrowUpRight size={14} />
                          <span>تصعيد</span>
                        </button>
                      </>
                    )}

                    {item.can_resubmit && (
                      <button
                        type="button"
                        onClick={() => {
                          setResubmitItem(item);
                          setResubmitReason(item.reason);
                        }}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#123D32] hover:bg-[#187A5A] text-white text-xs font-bold cursor-pointer"
                      >
                        <Send size={14} />
                        <span>استكمال وإعادة إرسال</span>
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Create Request Modal */}
      <Modal
        isOpen={createOpen}
        onClose={() => setCreateOpen(false)}
        title="تقديم طلب تشغيلي جديد"
      >
        <form onSubmit={handleCreateSubmit} className="space-y-3 text-sm">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold text-[var(--text-2)] mb-1">نوع الطلب</label>
              <select
                value={newType}
                onChange={(e) => setNewType(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] text-[var(--text)]"
              >
                {Object.entries(requestTypes).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-[var(--text-2)] mb-1">الأولوية</label>
              <select
                value={newPriority}
                onChange={(e) => setNewPriority(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] text-[var(--text)]"
              >
                <option value="Low">منخفضة</option>
                <option value="Medium">متوسطة</option>
                <option value="High">مرتفعة</option>
                <option value="Critical">حرجة</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-bold text-[var(--text-2)] mb-1">عنوان الطلب</label>
            <input
              type="text"
              required
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="مثال: تمديد موعد تسليم تحديث الخادم / طلب صلاحية وصول لنظام..."
              className="w-full px-3 py-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] text-[var(--text)] outline-none focus:border-[#187A5A]"
            />
          </div>

          {newType === "deadline_extension" && (
            <div>
              <label className="block text-xs font-bold text-[var(--text-2)] mb-1">الموعد المقترح الجديد</label>
              <input
                type="date"
                value={proposedDueDate}
                onChange={(e) => setProposedDueDate(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] text-[var(--text)]"
              />
            </div>
          )}

          {(newType === "access_request" || newType === "asset_request") && (
            <div>
              <label className="block text-xs font-bold text-[var(--text-2)] mb-1">
                {newType === "access_request" ? "النظام / الوحدة المطلوبة" : "الأصل / الجهاز المطلوب"}
              </label>
              <input
                type="text"
                value={targetModuleOrSystem}
                onChange={(e) => setTargetModuleOrSystem(e.target.value)}
                placeholder={newType === "access_request" ? "مثال: وحدة الاشتراكات / VPN" : "مثال: لابتوب بديل / شاشة"}
                className="w-full px-3 py-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] text-[var(--text)]"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-bold text-[var(--text-2)] mb-1">السبب والتفاصيل (إلزامي)</label>
            <textarea
              rows={3}
              required
              value={newReason}
              onChange={(e) => setNewReason(e.target.value)}
              placeholder="وضح المبرر التشغيلي والأثر المتوقع..."
              className="w-full px-3 py-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] text-[var(--text)] outline-none focus:border-[#187A5A]"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setCreateOpen(false)}
              className="px-4 py-2 rounded-xl border border-[var(--border)] text-xs font-bold text-[var(--text-2)] cursor-pointer"
            >
              إلغاء
            </button>
            <button
              type="submit"
              disabled={submittingCreate}
              className="px-4 py-2 rounded-xl bg-[#123D32] hover:bg-[#187A5A] text-white text-xs font-bold cursor-pointer disabled:opacity-50"
            >
              {submittingCreate ? "جارٍ الإرسال..." : "إرسال الطلب"}
            </button>
          </div>
        </form>
      </Modal>

      {/* Decision Modal */}
      <Modal
        isOpen={Boolean(decisionItem)}
        onClose={() => setDecisionItem(null)}
        title={`تسجيل قرار: ${decisionItem?.request_number || ""}`}
      >
        <form onSubmit={handleDecisionSubmit} className="space-y-3 text-sm">
          <div className="p-3 rounded-xl bg-[var(--surface-2)] text-xs space-y-1">
            <div className="font-bold text-[var(--text)]">{decisionItem?.title}</div>
            <div className="text-[var(--text-2)]">{decisionItem?.reason}</div>
          </div>
          <div>
            <label className="block text-xs font-bold text-[var(--text-2)] mb-1">القرار</label>
            <select
              value={decisionAction}
              onChange={(e) => setDecisionAction(e.target.value as "Approved" | "Returned" | "Rejected" | "Escalated")}
              className="w-full px-3 py-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] text-[var(--text)]"
            >
              <option value="Approved">اعتماد الطلب (Approved)</option>
              <option value="Returned">إعادة للاستكمال (Returned)</option>
              <option value="Rejected">رفض الطلب (Rejected)</option>
              <option value="Escalated">تصعيد للإدارة الأعلى (Escalated)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-bold text-[var(--text-2)] mb-1">
              ملاحظات القرار {decisionAction === "Rejected" || decisionAction === "Returned" ? "(إلزامي)" : "(اختياري)"}
            </label>
            <textarea
              rows={3}
              required={decisionAction === "Rejected" || decisionAction === "Returned"}
              value={decisionNotes}
              onChange={(e) => setDecisionNotes(e.target.value)}
              placeholder="اكتب مبرر القرار أو التوجيهات..."
              className="w-full px-3 py-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] text-[var(--text)] outline-none focus:border-[#187A5A]"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setDecisionItem(null)}
              className="px-4 py-2 rounded-xl border border-[var(--border)] text-xs font-bold text-[var(--text-2)] cursor-pointer"
            >
              إلغاء
            </button>
            <button
              type="submit"
              disabled={submittingDecision}
              className="px-4 py-2 rounded-xl bg-[#123D32] hover:bg-[#187A5A] text-white text-xs font-bold cursor-pointer disabled:opacity-50"
            >
              {submittingDecision ? "جارٍ الحفظ..." : "تأكيد القرار"}
            </button>
          </div>
        </form>
      </Modal>

      {/* Resubmit Modal */}
      <Modal
        isOpen={Boolean(resubmitItem)}
        onClose={() => setResubmitItem(null)}
        title={`استكمال وإعادة إرسال: ${resubmitItem?.request_number || ""}`}
      >
        <form onSubmit={handleResubmitSubmit} className="space-y-3 text-sm">
          {resubmitItem?.decision_notes && (
            <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 text-xs">
              <span className="font-bold">سبب الإعادة: </span>
              {resubmitItem.decision_notes}
            </div>
          )}
          <div>
            <label className="block text-xs font-bold text-[var(--text-2)] mb-1">التفاصيل المحدثة</label>
            <textarea
              rows={4}
              required
              value={resubmitReason}
              onChange={(e) => setResubmitReason(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] text-[var(--text)] outline-none focus:border-[#187A5A]"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setResubmitItem(null)}
              className="px-4 py-2 rounded-xl border border-[var(--border)] text-xs font-bold text-[var(--text-2)] cursor-pointer"
            >
              إلغاء
            </button>
            <button
              type="submit"
              disabled={submittingResubmit}
              className="px-4 py-2 rounded-xl bg-[#123D32] hover:bg-[#187A5A] text-white text-xs font-bold cursor-pointer disabled:opacity-50"
            >
              {submittingResubmit ? "جارٍ الإرسال..." : "إعادة الإرسال"}
            </button>
          </div>
        </form>
      </Modal>
    </DashboardLayout>
  );
}
