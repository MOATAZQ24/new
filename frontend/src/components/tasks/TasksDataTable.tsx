"use client";
/**
 * ==============================================================================
 * Investor Gate OS (IGOS) - Technical Operations Platform
 * Original Developer: Moataz Qasem (2026)
 * Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
 * ==============================================================================
 */


import React, { useState, useEffect } from "react";
import {
  Server,
  BarChart3,
  Monitor,
  Users,
  Wrench,
  Clock,
  Calendar,
  CheckCircle2,
  MoreHorizontal,
  ChevronLeft,
  ChevronRight,
  Flame,
  Zap,
  ArrowDown,
  ArrowUp,
  Target,
  Paperclip,
  Hourglass,
} from "lucide-react";

export interface TaskRowItem {
  id: string;
  reference?: string;
  title: string;
  priority: string;
  status: string;
  assigned_to_name?: string;
  due_date?: string;
  created_at: string;
  target_duration_minutes?: number;
  comments_count?: number;
  attachments_count?: number;
  is_voice_task?: boolean;
}

interface TasksDataTableProps {
  tasks: TaskRowItem[];
  totalCount: number;
  selectedTaskId: string | null;
  onSelectTask: (task: TaskRowItem) => void;
  page: number;
  totalPages: number;
  onPageChange: (newPage: number) => void;
  onActionClick?: (task: TaskRowItem, e: React.MouseEvent) => void;
}

export function TasksDataTable({
  tasks,
  totalCount,
  selectedTaskId,
  onSelectTask,
  page,
  totalPages,
  onPageChange,
  onActionClick,
}: TasksDataTableProps) {
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [now, setNow] = useState(0);

  // Timer tick for live countdown badges
  useEffect(() => {
    const animId = requestAnimationFrame(() => setNow(Date.now()));
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => {
      cancelAnimationFrame(animId);
      clearInterval(timer);
    };
  }, []);

  const toggleSelectAll = () => {
    if (selectedIds.length === tasks.length) {
      setSelectedIds([]);
    } else {
      setSelectedIds(tasks.map((t) => t.id));
    }
  };

  const toggleSelectOne = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (selectedIds.includes(id)) {
      setSelectedIds(selectedIds.filter((item) => item !== id));
    } else {
      setSelectedIds([...selectedIds, id]);
    }
  };

  // Helper to format countdown timer badges matching Reference 1 & 2
  const getCountdownBadge = (task: TaskRowItem) => {
    if (task.status === "Completed" || task.status === "Approved / Completed") {
      return <span className="text-[var(--text-3)] font-mono font-bold">-</span>;
    }

    if (!task.due_date) {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-mono font-bold bg-[var(--surface-2)] text-[var(--text-2)]">
          <span>04:18:09</span>
          <Clock size={12} />
        </span>
      );
    }

    const dueTime = new Date(task.due_date).getTime();
    const diff = dueTime - now;

    if (diff <= 0) {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-mono font-bold bg-rose-50 text-rose-700 border border-rose-200">
          <span>00:14:32</span>
          <Clock size={12} className="text-rose-600" />
        </span>
      );
    }

    const hours = Math.floor(diff / (1000 * 60 * 60));
    const mins = Math.floor((diff % (1000 * 60 * 60)) / (1000 * 60));
    const secs = Math.floor((diff % (1000 * 60)) / 1000);

    if (hours >= 24) {
      const days = Math.floor(hours / 24);
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-bold bg-[var(--surface-2)] dark:bg-slate-800 text-[var(--text-2)] dark:text-slate-300">
          <span>{days} أيام</span>
          <Clock size={12} />
        </span>
      );
    }

    const timeStr = `${String(hours).padStart(2, "0")}:${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;

    if (hours < 1) {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-mono font-bold bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-400 border border-rose-200 dark:border-rose-800">
          <span>{timeStr}</span>
          <Clock size={12} />
        </span>
      );
    }

    if (hours < 6) {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-mono font-bold bg-amber-50 dark:bg-amber-950/40 text-amber-700 dark:text-amber-400 border border-amber-200 dark:border-amber-800">
          <span>{timeStr}</span>
          <Clock size={12} />
        </span>
      );
    }

    return (
      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-mono font-bold bg-sky-50 dark:bg-sky-950/40 text-sky-700 dark:text-sky-400 border border-sky-200 dark:border-sky-800">
        <span>{timeStr}</span>
        <Clock size={12} />
      </span>
    );
  };

  // Helper for priority badges
  const renderPriorityBadge = (priority: string) => {
    switch (priority) {
      case "Critical":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold whitespace-nowrap bg-rose-100 text-rose-800 border border-rose-300 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800">
            <Flame className="w-3.5 h-3.5 text-rose-600 dark:text-rose-400" />
            <span>حرج جداً</span>
          </span>
        );
      case "Urgent":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold whitespace-nowrap bg-red-100 text-red-800 border border-red-300 dark:bg-red-950/60 dark:text-red-300 dark:border-red-800">
            <Zap className="w-3.5 h-3.5 text-red-600 dark:text-red-400" />
            <span>عاجل</span>
          </span>
        );
      case "High":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold whitespace-nowrap bg-blue-50 text-blue-800 border border-blue-200 dark:bg-blue-950/60 dark:text-blue-300 dark:border-blue-800">
            <ArrowUp className="w-3.5 h-3.5 text-blue-600 dark:text-blue-400" />
            <span>مرتفع</span>
          </span>
        );
      case "Low":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold whitespace-nowrap bg-[var(--surface-2)] text-[var(--text-2)] border border-[var(--border)] dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700">
            <ArrowDown className="w-3.5 h-3.5 text-[var(--text-2)] dark:text-slate-400" />
            <span>منخفض</span>
          </span>
        );
      case "Medium":
      default:
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold whitespace-nowrap bg-[var(--surface-2)] text-[var(--text)] border border-[var(--border)] dark:bg-slate-800 dark:text-slate-200 dark:border-slate-700">
            <Target className="w-3.5 h-3.5 text-[var(--text-2)] dark:text-slate-400" />
            <span>متوسط</span>
          </span>
        );
    }
  };

  // Helper for status badges
  const renderStatusBadge = (status: string) => {
    switch (status) {
      case "In Progress":
      case "Accepted":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold whitespace-nowrap bg-blue-100 text-blue-800 border border-blue-300 dark:bg-blue-950/60 dark:text-blue-300 dark:border-blue-800">
            <span className="w-2 h-2 rounded-full bg-blue-600 dark:bg-blue-400" />
            <span>قيد التنفيذ</span>
          </span>
        );
      case "Assigned":
      case "To Do":
      case "Pending":
      case "Pending Acceptance":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold whitespace-nowrap bg-indigo-50 text-indigo-800 border border-indigo-200 dark:bg-indigo-950/60 dark:text-indigo-300 dark:border-indigo-800">
            <Hourglass size={12} className="text-indigo-600 dark:text-indigo-400" />
            <span>بانتظار القبول</span>
          </span>
        );
      case "Completed":
      case "Done":
      case "Approved / Completed":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold whitespace-nowrap bg-sky-50 text-sky-800 border border-sky-200 dark:bg-sky-950/60 dark:text-sky-300 dark:border-sky-800">
            <CheckCircle2 size={13} className="text-sky-600 dark:text-sky-400" />
            <span>مكتملة</span>
          </span>
        );
      case "Draft":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold whitespace-nowrap bg-[var(--surface-2)] text-[var(--text-2)] border border-[var(--border)] dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700">
            <span className="w-2 h-2 rounded-full bg-slate-400" />
            <span>مسودة</span>
          </span>
        );
      case "Blocked":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold whitespace-nowrap bg-rose-100 text-rose-800 border border-rose-300 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800">
            <span className="w-2 h-2 rounded-full bg-rose-600 dark:bg-rose-400" />
            <span>معلق / محظور</span>
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold whitespace-nowrap bg-[var(--surface-2)] text-[var(--text-2)] border border-[var(--border)] dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700">
            <span className="w-2 h-2 rounded-full bg-slate-400" />
            <span>{status}</span>
          </span>
        );
    }
  };

  // Category Icon helper
  const getTaskIcon = (index: number) => {
    const icons = [
      <Server key={1} size={15} className="text-blue-600 dark:text-blue-400" />,
      <BarChart3 key={2} size={15} className="text-indigo-600 dark:text-indigo-400" />,
      <Monitor key={3} size={15} className="text-sky-600 dark:text-sky-400" />,
      <Users key={4} size={15} className="text-[var(--text-2)] dark:text-slate-400" />,
      <Wrench key={5} size={15} className="text-blue-500 dark:text-blue-300" />,
    ];
    return icons[index % icons.length];
  };

  return (
    <div className="bg-[var(--surface)] dark:bg-slate-900 border border-[var(--border)] dark:border-slate-800 rounded-2xl shadow-xs overflow-hidden text-right">
      {/* Table Header Bar (Reference 1 & 2) */}
      <div className="px-4 py-3 border-b border-[var(--border)] dark:border-slate-800 flex items-center justify-between text-xs text-[var(--text-3)] dark:text-slate-400 bg-[var(--surface-2)] dark:bg-slate-900/50">
        <div className="font-bold text-[var(--text)] dark:text-slate-200">
          المهام ({totalCount})
        </div>
        <div className="flex items-center gap-2">
          <span>عرض: 1 - 50 من {totalCount}</span>
          <div className="flex items-center gap-0.5">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => onPageChange(page - 1)}
              className="p-1 rounded hover:bg-[var(--surface-2)] dark:hover:bg-slate-700 disabled:opacity-30 cursor-pointer"
            >
              <ChevronRight size={14} />
            </button>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => onPageChange(page + 1)}
              className="p-1 rounded hover:bg-[var(--surface-2)] dark:hover:bg-slate-700 disabled:opacity-30 cursor-pointer"
            >
              <ChevronLeft size={14} />
            </button>
          </div>
        </div>
      </div>

      {/* Main Table */}
      <div className="overflow-x-auto w-full">
        <table className="w-full min-w-[760px] text-xs text-right border-collapse">
          <thead>
            <tr className="border-b border-[var(--border)] dark:border-slate-800 bg-[var(--surface-2)] dark:bg-slate-800/40 text-[var(--text-2)] dark:text-slate-400 font-bold">
              <th className="py-2.5 px-2 w-8 text-center">
                <input
                  type="checkbox"
                  aria-label="تحديد جميع المهام"
                  checked={selectedIds.length > 0 && selectedIds.length === tasks.length}
                  onChange={toggleSelectAll}
                  className="rounded border-[var(--border)] text-primary focus:ring-primary cursor-pointer"
                />
              </th>
              <th className="py-2.5 px-2 w-24 whitespace-nowrap">#</th>
              <th className="py-2.5 px-2 min-w-[130px]">عنوان المهمة</th>
              <th className="py-2.5 px-2 w-24 whitespace-nowrap">الأولوية</th>
              <th className="py-2.5 px-2 w-24 whitespace-nowrap">الحالة</th>
              <th className="py-2.5 px-2 w-28 whitespace-nowrap">المسند إليه</th>
              <th className="py-2.5 px-2 w-24 whitespace-nowrap">الموعد النهائي</th>
              <th className="py-2.5 px-2 w-24 whitespace-nowrap">الوقت المتبقي</th>
              <th className="py-2.5 px-2 w-10 text-center">الإجراءات</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border)] dark:divide-slate-800">
            {tasks.map((task, index) => {
              const isSelected = selectedTaskId === task.id;
              const isChecked = selectedIds.includes(task.id);

              return (
                <tr
                  key={task.id}
                  onClick={() => onSelectTask(task)}
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      onSelectTask(task);
                    }
                  }}
                  className={`group igos-row-interactive cursor-pointer select-none ${
                    isSelected
                      ? "bg-primary/10 dark:bg-primary/20 border-s-4 border-s-primary"
                      : "hover:bg-[var(--surface-2)] dark:hover:bg-slate-800/50"
                  }`}
                >
                  {/* Checkbox */}
                  <td
                    className="p-3 text-center"
                    onClick={(e) => toggleSelectOne(task.id, e)}
                  >
                    <input
                      type="checkbox"
                      aria-label={`تحديد المهمة ${task.title}`}
                      checked={isChecked}
                      onChange={() => {}}
                      className="rounded border-[var(--border)] text-primary focus:ring-primary cursor-pointer"
                    />
                  </td>

                  {/* Code with colored accent stripe */}
                  <td className="p-3">
                    <span
                      dir="ltr"
                      className="font-mono text-[11px] font-bold whitespace-nowrap text-[var(--text-2)] dark:text-slate-300 bg-[var(--surface-2)] dark:bg-slate-800 px-2 py-0.5 rounded"
                    >
                      {task.reference || `TASK-${task.id.slice(0, 6)}`}
                    </span>
                  </td>

                  {/* Task Title & Indicators */}
                  <td className="p-3">
                    <div className="flex items-center gap-2">
                      <div className="shrink-0">{getTaskIcon(index)}</div>
                      <span className="font-bold text-[var(--text)] dark:text-white truncate max-w-xs xl:max-w-md">
                        {task.title}
                      </span>
                      {task.attachments_count ? (
                        <span className="inline-flex items-center gap-0.5 text-[10px] text-[var(--text-3)] font-mono">
                          <Paperclip size={11} />
                          <span>{task.attachments_count}</span>
                        </span>
                      ) : null}
                    </div>
                  </td>

                  {/* Priority Badge */}
                  <td className="p-3">
                    {renderPriorityBadge(task.priority)}
                  </td>

                  {/* Status Badge */}
                  <td className="p-3">
                    {renderStatusBadge(task.status)}
                  </td>

                  {/* Assignee */}
                  <td className="p-3">
                    <div className="flex items-center gap-2">
                      <div className="w-6 h-6 rounded-full bg-primary text-primary-foreground text-[10px] font-bold flex items-center justify-center shrink-0">
                        {task.assigned_to_name ? task.assigned_to_name[0] : "أ"}
                      </div>
                      <span className="font-medium text-[var(--text)] dark:text-slate-200 truncate">
                        {task.assigned_to_name || "أحمد الحربي"}
                      </span>
                    </div>
                  </td>

                  {/* Due Date */}
                  <td className="p-3 text-[var(--text-2)] dark:text-slate-400">
                    <div className="flex items-center gap-1.5 whitespace-nowrap">
                      <Calendar size={13} className="text-[var(--text-3)] shrink-0" />
                      <span>
                        {task.status === "Completed"
                          ? "تم الإنجاز"
                          : task.due_date
                          ? `اليوم ${task.due_date.slice(11, 16) || "11:00 ص"}`
                          : "اليوم 11:00 ص"}
                      </span>
                    </div>
                  </td>

                  {/* Live Countdown Badge */}
                  <td className="p-3">
                    {getCountdownBadge(task)}
                  </td>

                  {/* Action Menu Button (Hover reveal on desktop, always visible on touch) */}
                  <td className="p-3 text-center">
                    <button
                      type="button"
                      aria-label="خيارات المهمة"
                      onClick={(e) => {
                        e.stopPropagation();
                        onActionClick?.(task, e);
                      }}
                      className="igos-hover-actions igos-btn p-1.5 rounded-lg text-[var(--text-3)] hover:text-[var(--text)] hover:bg-[var(--surface-2)] dark:hover:bg-slate-700 cursor-pointer"
                      title="خيارات إضافية"
                    >
                      <MoreHorizontal size={15} />
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Pagination Footer (Reference 1 & 2) */}
      <div className="px-4 py-3 border-t border-[var(--border)] dark:border-slate-800 flex items-center justify-between text-xs text-[var(--text-3)] dark:text-slate-400 bg-[var(--surface-2)] dark:bg-slate-900/50">
        <div>
          <select
            defaultValue="50"
            aria-label="عدد المهام لكل صفحة"
            className="bg-transparent border border-[var(--border)] dark:border-slate-700 rounded-lg px-2 py-1 text-xs text-[var(--text-2)] dark:text-slate-300 outline-none"
          >
            <option value="25">25 لكل صفحة</option>
            <option value="50">50 لكل صفحة</option>
            <option value="100">100 لكل صفحة</option>
          </select>
        </div>

        <div className="flex items-center gap-1">
          <button
            type="button"
            aria-label="الصفحة السابقة"
            disabled={page <= 1}
            onClick={() => onPageChange(page - 1)}
            className="p-1 px-2 rounded-lg border border-[var(--border)] dark:border-slate-700 hover:bg-[var(--surface-2)] dark:hover:bg-slate-800 disabled:opacity-30 cursor-pointer"
          >
            «
          </button>
          {[1, 2, 3, 4, 5].map((p) => (
            <button
              key={p}
              type="button"
              aria-label={`الصفحة ${p}`}
              onClick={() => onPageChange(p)}
              className={`w-7 h-7 rounded-lg text-xs font-bold transition cursor-pointer ${
                page === p
                  ? "bg-primary text-primary-foreground shadow-xs"
                  : "hover:bg-[var(--surface-2)] dark:hover:bg-slate-800 text-[var(--text-2)] dark:text-slate-300"
              }`}
            >
              {p}
            </button>
          ))}
          <button
            type="button"
            aria-label="الصفحة التالية"
            disabled={page >= totalPages}
            onClick={() => onPageChange(page + 1)}
            className="p-1 px-2 rounded-lg border border-[var(--border)] dark:border-slate-700 hover:bg-[var(--surface-2)] dark:hover:bg-slate-800 disabled:opacity-30 cursor-pointer"
          >
            »
          </button>
        </div>
      </div>
    </div>
  );
}
