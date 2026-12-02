"use client";
/**
 * ==============================================================================
 * Investor Gate OS (IGOS) - Technical Operations Platform
 * Original Developer: Moataz Qasem (2026)
 * Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
 * ==============================================================================
 */

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronLeft, Home } from "lucide-react";

export interface BreadcrumbItem {
  label: string;
  href?: string;
}

interface PageHeaderProps {
  title: string;
  description?: string;
  icon?: React.ReactNode;
  badge?: React.ReactNode;
  actions?: React.ReactNode;
  breadcrumbs?: BreadcrumbItem[];
}

const ROUTE_LABELS: Record<string, string> = {
  "my-work": "أعمالي",
  requests: "مركز الطلبات",
  tasks: "المهام",
  tickets: "مكتب المساعدة",
  approvals: "اعتمادات الشراء",
  assets: "الأصول التقنية",
  custody: "العهدة والتسليم",
  infrastructure: "البنية التحتية",
  subscriptions: "الاشتراكات والتراخيص",
  "digital-assets": "خزنة الأصول الرقمية",
  employees: "الموظفون",
  companies: "الهيكل التنظيمي",
  reports: "التقارير والتحليلات",
  notifications: "الإشعارات",
  help: "قاعدة المعرفة",
  settings: "الإعدادات",
  "work-management": "التوزيع و SLA",
};

export function PageHeader({
  title,
  description,
  icon,
  badge,
  actions,
  breadcrumbs,
}: PageHeaderProps) {
  const pathname = usePathname() || "/";

  const derivedCrumbs: BreadcrumbItem[] = React.useMemo(() => {
    if (breadcrumbs && breadcrumbs.length > 0) return breadcrumbs;
    const segments = pathname.split("/").filter(Boolean);
    if (segments.length === 0) return [];
    const items: BreadcrumbItem[] = [{ label: "الرئيسية", href: "/" }];
    let acc = "";
    segments.forEach((seg, idx) => {
      acc += `/${seg}`;
      const isLast = idx === segments.length - 1;
      items.push({
        label: ROUTE_LABELS[seg] || seg,
        href: isLast ? undefined : acc,
      });
    });
    return items;
  }, [breadcrumbs, pathname]);

  return (
    <div className="space-y-2 pb-4 border-b border-[var(--border)]">
      {derivedCrumbs.length > 1 && (
        <nav aria-label="مسار التنقل" className="flex flex-wrap items-center gap-1.5 text-[11px] text-[var(--text-3)]">
          {derivedCrumbs.map((crumb, idx) => {
            const isFirst = idx === 0;
            return (
              <React.Fragment key={`${crumb.label}-${idx}`}>
                {idx > 0 && <ChevronLeft size={12} className="opacity-60 rtl:rotate-0 ltr:rotate-180 shrink-0" />}
                {crumb.href ? (
                  <Link
                    href={crumb.href}
                    className="inline-flex items-center gap-1 hover:text-[var(--primary)] transition-colors font-medium"
                  >
                    {isFirst && <Home size={11} />}
                    <span>{crumb.label}</span>
                  </Link>
                ) : (
                  <span className="font-bold text-[var(--text-2)]">{crumb.label}</span>
                )}
              </React.Fragment>
            );
          })}
        </nav>
      )}

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-start gap-3 min-w-[260px] flex-1">
          {icon && (
            <div className="w-10 h-10 rounded-xl bg-[var(--primary-soft)] text-[var(--primary)] flex items-center justify-center shrink-0 mt-0.5">
              {icon}
            </div>
          )}
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-xl sm:text-2xl font-bold text-[var(--text)] tracking-tight leading-snug">
                {title}
              </h1>
              {badge}
            </div>
            {description && (
              <p className="text-xs sm:text-sm text-[var(--text-2)] mt-1 leading-relaxed">
                {description}
              </p>
            )}
          </div>
        </div>

        {actions && (
          <div className="flex flex-wrap items-center gap-2.5 max-w-full lg:justify-end">{actions}</div>
        )}
      </div>
    </div>
  );
}

export default PageHeader;
