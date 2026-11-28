"use client";
/**
 * ==============================================================================
 * Investor Gate OS (IGOS) - Technical Operations Platform
 * Original Developer: Moataz Qasem (2026)
 * Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
 * ==============================================================================
 */

import React, { useCallback, useEffect, useState } from "react";
import { Shield, Send, Bell, Settings, UserPlus, CheckCircle2, Lock, RotateCcw, SlidersHorizontal } from "lucide-react";
import { api } from "@/lib/api";
import { useToast } from "@/context/ToastContext";
import TelegramLinkingModal from "@/components/telegram/TelegramLinkingModal";

interface AccessProfileData {
  employee_id: string;
  full_name: string;
  email: string | null;
  has_user_account: boolean;
  user: {
    id: string;
    username: string;
    email: string | null;
    account_status: string;
    is_superadmin: boolean;
    role_name: string;
    membership_status: string;
    last_login: string | null;
  } | null;
  telegram: {
    is_verified: boolean;
    telegram_username: string | null;
    notifications_enabled: boolean;
    data_scope: string;
    allowed_modules: string[];
  };
  module_access?: Record<string, boolean>;
  module_overrides?: Record<string, boolean>;
  module_catalog?: { key: string; label_ar: string; desc_ar: string }[];
  available_roles: string[];
  can_edit_access: boolean;
}

const ROLE_LABELS_AR: Record<string, string> = {
  Employee: "موظف (Employee)",
  "IT Technician": "فني تقنية معلومات (IT Technician)",
  "IT Manager": "مدير تقنية معلومات (IT Manager)",
  "Company Admin": "مدير شركة (Company Admin)",
  Auditor: "مدقق ومراجع (Auditor)",
};

interface EmployeeAccessPanelProps {
  employeeId: string;
  employeeName: string;
  companyId?: string;
  onUpdated?: () => void;
}

export function EmployeeAccessPanel({
  employeeId,
  employeeName,
  companyId,
  onUpdated,
}: EmployeeAccessPanelProps) {
  const toast = useToast();
  const [data, setData] = useState<AccessProfileData | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  // Editable access fields
  const [roleName, setRoleName] = useState("Employee");
  const [accountStatus, setAccountStatus] = useState("Active");
  const [newPassword, setNewPassword] = useState("");
  const [tgNotifs, setTgNotifs] = useState(true);
  const [moduleAccess, setModuleAccess] = useState<Record<string, boolean>>({});
  const [savingModules, setSavingModules] = useState(false);

  // Account creation fields (when employee has no linked account yet)
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [newUsername, setNewUsername] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [tempPasswordBanner, setTempPasswordBanner] = useState<string | null>(null);

  // Telegram Modal & quick test
  const [tgModalOpen, setTgModalOpen] = useState(false);
  const [sendingTest, setSendingTest] = useState(false);

  const loadAccess = useCallback(async () => {
    if (!employeeId) return;
    setLoading(true);
    try {
      const res = await api.get<AccessProfileData>(`/employees/${employeeId}/access`);
      const d = res.data;
      setData(d);
      setRoleName(d.user?.role_name || "Employee");
      setAccountStatus(d.user?.account_status || "Active");
      setTgNotifs(Boolean(d.telegram?.notifications_enabled));
      setModuleAccess(d.module_access || {});
      setNewEmail(d.email || "");
    } catch {
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [employeeId]);

  useEffect(() => {
    void loadAccess();
  }, [loadAccess]);

  const handleSaveAccess = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!data?.can_edit_access) return;
    setSaving(true);
    setTempPasswordBanner(null);
    try {
      const payload: Record<string, unknown> = {
        role_name: roleName,
        account_status: accountStatus,
        telegram_notifications_enabled: data.telegram.is_verified ? tgNotifs : undefined,
      };
      if (!data.has_user_account && showCreateForm) {
        payload.create_account = true;
        payload.username = newUsername.trim();
        payload.email = newEmail.trim();
        if (newPassword.trim()) payload.password = newPassword.trim();
      } else if (newPassword.trim()) {
        payload.password = newPassword.trim();
      }
      const res = await api.put<{ temporary_password?: string }>(`/employees/${employeeId}/access`, payload);
      if (res.data?.temporary_password) {
        setTempPasswordBanner(res.data.temporary_password);
      }
      setNewPassword("");
      setShowCreateForm(false);
      toast.success("تم حفظ صلاحيات وإعدادات الموظف بنجاح");
      await loadAccess();
      onUpdated?.();
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "تعذر تحديث صلاحيات الموظف");
    } finally {
      setSaving(false);
    }
  };

  const handleToggleModule = async (moduleKey: string) => {
    if (!data?.can_edit_access || !data.has_user_account || data.user?.is_superadmin) return;
    const nextMap = { ...moduleAccess, [moduleKey]: !moduleAccess[moduleKey] };
    setModuleAccess(nextMap);
    setSavingModules(true);
    try {
      await api.put(`/employees/${employeeId}/access`, { module_permissions: nextMap });
      toast.success(nextMap[moduleKey] ? "تم تفعيل صلاحية الوصول للقسم" : "تم إغلاق الوصول للقسم");
      onUpdated?.();
    } catch (err: unknown) {
      setModuleAccess(moduleAccess);
      toast.error(err instanceof Error ? err.message : "تعذر تحديث صلاحية القسم");
    } finally {
      setSavingModules(false);
    }
  };

  const handleResetModules = async () => {
    if (!data?.can_edit_access || !data.has_user_account) return;
    setSavingModules(true);
    try {
      await api.put(`/employees/${employeeId}/access`, { reset_module_permissions: true });
      toast.success("تمت إعادة ضبط صلاحيات الأقسام حسب الدور الافتراضي");
      await loadAccess();
      onUpdated?.();
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "تعذر إعادة الضبط");
    } finally {
      setSavingModules(false);
    }
  };

  const handleSendTestAlert = async () => {
    setSendingTest(true);
    try {
      await api.post(`/telegram/links/${employeeId}/test-notification`);
      toast.success("تم إرسال رسالة اختبار عبر Telegram بنجاح");
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "تعذر إرسال رسالة الاختبار");
    } finally {
      setSendingTest(false);
    }
  };

  if (loading) {
    return (
      <div className="bg-[var(--surface)] rounded-2xl border border-[var(--border)] p-5 text-xs text-[var(--text-3)]">
        جاري تحميل صلاحيات الموظف وإعدادات Telegram...
      </div>
    );
  }

  if (!data) return null;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Card 1: Role & System Access Management */}
        <form
          onSubmit={handleSaveAccess}
          className="bg-[var(--surface)] rounded-2xl border border-[var(--border)] p-5 shadow-xs space-y-4"
        >
          <div className="flex items-center justify-between gap-2 pb-3 border-b border-[var(--border)]">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-xl bg-[#123D32]/10 text-[#123D32] dark:text-emerald-400 flex items-center justify-center">
                <Shield size={16} />
              </div>
              <div>
                <h3 className="text-sm font-bold text-[var(--text)]">الصلاحيات وحساب النظام</h3>
                <p className="text-[11px] text-[var(--text-3)]">إدارة الدور الوظيفي وحالة الدخول مباشرة من ملف الموظف</p>
              </div>
            </div>
            {data.has_user_account && data.user && (
              <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800 font-mono">
                @{data.user.username}
              </span>
            )}
          </div>

          {tempPasswordBanner && (
            <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 space-y-1">
              <div className="font-bold flex items-center gap-1.5">
                <CheckCircle2 size={14} className="text-amber-600" />
                <span>تم إنشاء حساب الدخول — كلمة المرور المؤقتة:</span>
              </div>
              <code className="block font-mono font-bold text-sm bg-white px-2.5 py-1 rounded border border-amber-200 select-all" dir="ltr">
                {tempPasswordBanner}
              </code>
            </div>
          )}

          {!data.has_user_account && !showCreateForm ? (
            <div className="p-4 rounded-xl bg-[var(--surface-2)] border border-dashed border-[var(--border)] text-center space-y-2.5">
              <p className="text-xs text-[var(--text-2)] font-medium">
                لا يملك هذا الموظف حساب دخول على النظام حتى الآن.
              </p>
              {data.can_edit_access && (
                <button
                  type="button"
                  onClick={() => setShowCreateForm(true)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#123D32] hover:bg-[#187A5A] text-white text-xs font-bold transition-colors cursor-pointer"
                >
                  <UserPlus size={14} />
                  <span>إنشاء حساب دخول وتعيين الصلاحيات</span>
                </button>
              )}
            </div>
          ) : (
            <div className="space-y-3 text-xs">
              {!data.has_user_account && showCreateForm && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 p-3 rounded-xl bg-[var(--surface-2)] border border-[var(--border)]">
                  <div>
                    <label className="block font-bold text-[var(--text-2)] mb-1">اسم المستخدم *</label>
                    <input
                      type="text"
                      required
                      value={newUsername}
                      onChange={(e) => setNewUsername(e.target.value)}
                      placeholder="مثال: ahmad_ops"
                      dir="ltr"
                      className="w-full px-3 py-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] font-mono outline-none focus:border-[#187A5A]"
                    />
                  </div>
                  <div>
                    <label className="block font-bold text-[var(--text-2)] mb-1">البريد الإلكتروني *</label>
                    <input
                      type="email"
                      required
                      value={newEmail}
                      onChange={(e) => setNewEmail(e.target.value)}
                      placeholder="user@company.sa"
                      dir="ltr"
                      className="w-full px-3 py-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] font-mono outline-none focus:border-[#187A5A]"
                    />
                  </div>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block font-bold text-[var(--text-2)] mb-1">الدور والصلاحية</label>
                  <select
                    value={roleName}
                    disabled={!data.can_edit_access || Boolean(data.user?.is_superadmin)}
                    onChange={(e) => setRoleName(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] text-[var(--text)] outline-none focus:border-[#187A5A] disabled:opacity-60"
                  >
                    {data.available_roles.map((r) => (
                      <option key={r} value={r}>
                        {ROLE_LABELS_AR[r] || r}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block font-bold text-[var(--text-2)] mb-1">حالة الحساب</label>
                  <select
                    value={accountStatus}
                    disabled={!data.can_edit_access || Boolean(data.user?.is_superadmin)}
                    onChange={(e) => setAccountStatus(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] text-[var(--text)] outline-none focus:border-[#187A5A] disabled:opacity-60"
                  >
                    <option value="Active">نشط (Active)</option>
                    <option value="Suspended">موقوف مؤقتاً (Suspended)</option>
                    <option value="Inactive">معطل (Inactive)</option>
                  </select>
                </div>
              </div>

              {data.can_edit_access && !data.user?.is_superadmin && (
                <div>
                  <label className="block font-bold text-[var(--text-2)] mb-1 flex items-center gap-1">
                    <Lock size={12} />
                    <span>{data.has_user_account ? "تعيين كلمة مرور جديدة (اختياري)" : "كلمة المرور (تُولد تلقائياً إذا تُركت فارغة)"}</span>
                  </label>
                  <input
                    type="password"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full px-3 py-2 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] outline-none focus:border-[#187A5A]"
                  />
                </div>
              )}

              {data.can_edit_access && !data.user?.is_superadmin && (
                <div className="pt-1 flex items-center justify-end gap-2">
                  {showCreateForm && (
                    <button
                      type="button"
                      onClick={() => setShowCreateForm(false)}
                      className="px-3 py-2 rounded-xl border border-[var(--border)] text-[var(--text-2)] font-semibold cursor-pointer"
                    >
                      إلغاء
                    </button>
                  )}
                  <button
                    type="submit"
                    disabled={saving}
                    className="px-4 py-2 rounded-xl bg-[#123D32] hover:bg-[#187A5A] disabled:opacity-50 text-white font-bold transition-colors cursor-pointer"
                  >
                    {saving ? "جارٍ الحفظ..." : "حفظ الصلاحيات"}
                  </button>
                </div>
              )}
            </div>
          )}
        </form>

        {/* Card 2: Telegram Bot Integration & Permissions */}
        <div className="bg-[var(--surface)] rounded-2xl border border-[var(--border)] p-5 shadow-xs flex flex-col justify-between gap-4">
          <div className="space-y-3">
            <div className="flex items-center justify-between gap-2 pb-3 border-b border-[var(--border)]">
              <div className="flex items-center gap-2">
                <div className="w-8 h-8 rounded-xl bg-sky-100 dark:bg-sky-900/30 text-sky-600 flex items-center justify-center">
                  <Send size={16} />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-[var(--text)]">التحكم ببوت Telegram</h3>
                  <p className="text-[11px] text-[var(--text-3)]">حالة الربط، نطاق الأوامر، والإشعارات الفورية</p>
                </div>
              </div>
              <span
                className={`px-2.5 py-1 rounded-full text-[11px] font-bold border ${
                  data.telegram.is_verified
                    ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800"
                    : "bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700"
                }`}
              >
                {data.telegram.is_verified ? "مرتبط ومفعل" : "غير مرتبط"}
              </span>
            </div>

            <div className="grid grid-cols-2 gap-2.5 text-xs">
              <div className="p-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)]">
                <div className="text-[10px] text-[var(--text-3)]">حساب تليجرام</div>
                <div className="font-mono font-bold text-[var(--text)] mt-0.5" dir="ltr">
                  {data.telegram.is_verified
                    ? data.telegram.telegram_username
                      ? `@${data.telegram.telegram_username}`
                      : "موثق"
                    : "—"}
                </div>
              </div>
              <div className="p-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)]">
                <div className="text-[10px] text-[var(--text-3)]">نطاق بيانات البوت</div>
                <div className="font-bold text-[var(--text)] mt-0.5">{data.telegram.data_scope || "Self"}</div>
              </div>
            </div>

            {data.telegram.is_verified && data.can_edit_access && (
              <label className="flex items-center justify-between p-3 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs cursor-pointer">
                <span className="font-semibold text-[var(--text)]">استلام إشعارات المهام والتعاميم عبر Telegram</span>
                <input
                  type="checkbox"
                  checked={tgNotifs}
                  onChange={async (e) => {
                    const nextVal = e.target.checked;
                    setTgNotifs(nextVal);
                    try {
                      await api.put(`/employees/${employeeId}/access`, { telegram_notifications_enabled: nextVal });
                      toast.success(nextVal ? "تم تفعيل إشعارات Telegram" : "تم كتم إشعارات Telegram");
                    } catch {
                      setTgNotifs(!nextVal);
                      toast.error("تعذر تحديث حالة إشعارات Telegram");
                    }
                  }}
                  className="w-4 h-4 rounded text-[#123D32] focus:ring-[#187A5A]"
                />
              </label>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-[var(--border)]">
            <button
              type="button"
              onClick={() => setTgModalOpen(true)}
              className="flex-1 inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#1D4ED8] hover:bg-[#2563EB] text-white text-xs font-bold transition-colors cursor-pointer"
            >
              <Settings size={14} />
              <span>{data.telegram.is_verified ? "إدارة أزرار وصلاحيات Telegram" : "ربط حساب Telegram الآن"}</span>
            </button>
            {data.telegram.is_verified && (
              <button
                type="button"
                onClick={() => void handleSendTestAlert()}
                disabled={sendingTest}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-blue-200 bg-blue-50 hover:bg-blue-100 text-blue-700 text-xs font-bold transition-colors cursor-pointer disabled:opacity-50"
              >
                <Bell size={14} />
                <span>{sendingTest ? "جاري الإرسال..." : "رسالة اختبار"}</span>
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Card 3: Easy Module Access Toggles (Subscriptions, Help Desk, Assets, etc.) */}
      {data.has_user_account && data.module_catalog && data.module_catalog.length > 0 && (
        <div className="bg-[var(--surface)] rounded-2xl border border-[var(--border)] p-5 shadow-xs space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--border)]">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-xl bg-[#123D32]/10 text-[#123D32] dark:text-emerald-400 flex items-center justify-center">
                <SlidersHorizontal size={16} />
              </div>
              <div>
                <h3 className="text-sm font-bold text-[var(--text)]">صلاحيات الوصول للأقسام والوحدات</h3>
                <p className="text-[11px] text-[var(--text-3)]">
                  فعّل أو أوقف وصول الموظف لأي قسم بضغطة واحدة (الاشتراكات، مكتب المساعدة، الأصول، التقارير...)
                </p>
              </div>
            </div>
            {data.can_edit_access && !data.user?.is_superadmin && (
              <button
                type="button"
                disabled={savingModules}
                onClick={() => void handleResetModules()}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[var(--border)] hover:bg-[var(--surface-2)] text-[11px] font-bold text-[var(--text-2)] transition cursor-pointer disabled:opacity-50"
              >
                <RotateCcw size={13} />
                <span>إعادة ضبط حسب الدور</span>
              </button>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
            {data.module_catalog.map((mod) => {
              const enabled = Boolean(moduleAccess[mod.key]);
              const locked = !data.can_edit_access || Boolean(data.user?.is_superadmin) || savingModules;
              return (
                <button
                  key={mod.key}
                  type="button"
                  disabled={locked}
                  onClick={() => void handleToggleModule(mod.key)}
                  className={`flex items-center justify-between gap-3 p-3 rounded-xl border text-right transition-all ${
                    enabled
                      ? "border-[#187A5A]/40 bg-[#187A5A]/[0.06] dark:bg-emerald-950/30"
                      : "border-[var(--border)] bg-[var(--surface-2)]/60 opacity-80"
                  } ${locked ? "cursor-default" : "cursor-pointer hover:border-[#187A5A]"}`}
                >
                  <div className="min-w-0">
                    <div className="text-xs font-bold text-[var(--text)] truncate">{mod.label_ar}</div>
                    <div className="text-[10px] text-[var(--text-3)] truncate mt-0.5">{mod.desc_ar}</div>
                  </div>
                  <div
                    className={`w-10 h-5 rounded-full p-0.5 transition-colors shrink-0 flex items-center ${
                      enabled ? "bg-[#187A5A] justify-start" : "bg-slate-300 dark:bg-slate-700 justify-end"
                    }`}
                  >
                    <span className="w-4 h-4 rounded-full bg-white shadow-xs block" />
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      )}

      <TelegramLinkingModal
        isOpen={tgModalOpen}
        onClose={() => {
          setTgModalOpen(false);
          void loadAccess();
        }}
        employeeId={employeeId}
        employeeName={employeeName}
        companyId={companyId}
        initialTab={data.telegram.is_verified ? "permissions" : "overview"}
        onVerified={() => {
          void loadAccess();
          onUpdated?.();
        }}
      />
    </div>
  );
}
