/**
 * ==============================================================================
 * Investor Gate OS (IGOS) - Technical Operations Platform
 * Original Developer: Moataz Qasem (2026)
 * Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
 * ==============================================================================
 */

"use client";

import React, { useEffect, useRef } from "react";
import { X, Maximize2, Minimize2 } from "lucide-react";

interface MasterDetailLayoutProps {
  masterContent: React.ReactNode;
  detailContent: React.ReactNode | null;
  hasSelection: boolean;
  onCloseDetail: () => void;
  masterWidthPercentage?: number; // e.g. 55% or 60%
  headerControls?: React.ReactNode;
  emptyDetailPlaceholder?: React.ReactNode;
  className?: string;
}

export function MasterDetailLayout({
  masterContent,
  detailContent,
  hasSelection,
  onCloseDetail,
  masterWidthPercentage = 58,
  headerControls,
  emptyDetailPlaceholder,
  className = "",
}: MasterDetailLayoutProps) {
  const masterContainerRef = useRef<HTMLDivElement>(null);
  const detailContainerRef = useRef<HTMLDivElement>(null);

  // Close detail on Escape key
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && hasSelection) {
        onCloseDetail();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [hasSelection, onCloseDetail]);

  return (
    <div className={`w-full flex flex-col space-y-3 ${className}`}>
      {/* Optional Top Context Controls / Filter Ribbon */}
      {headerControls && <div>{headerControls}</div>}

      {/* Main Split Architecture Container */}
      <div className="relative w-full flex flex-col lg:flex-row gap-4 h-[calc(100vh-180px)] min-h-[580px] overflow-hidden">
        {/* 1. MASTER LIST CONTAINER (Independent Scrollable) */}
        <div
          ref={masterContainerRef}
          className={`h-full overflow-y-auto overscroll-contain transition-all duration-200 min-w-0 ${
            hasSelection
              ? "w-full lg:w-[62%] shrink-0"
              : "w-full"
          }`}
        >
          {masterContent}
        </div>

        {/* 2. DETAIL PANEL CONTAINER (Independent Scrollable) - DESKTOP */}
        <div
          ref={detailContainerRef}
          className={`hidden lg:flex flex-col h-full overflow-hidden transition-all duration-200 min-w-0 ${
            hasSelection
              ? "flex-1 min-w-[350px] opacity-100 igos-drawer-in"
              : "hidden opacity-0"
          }`}
        >
          {hasSelection && detailContent ? detailContent : (emptyDetailPlaceholder || null)}
        </div>

        {/* 3. DETAIL PANEL CONTAINER - MOBILE OVERLAY / SLIDE-OVER (< lg) */}
        {hasSelection && detailContent && (
          <div
            onClick={onCloseDetail}
            className="block lg:hidden fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex flex-col justify-end igos-fade-in"
          >
            <div
              onClick={(e) => e.stopPropagation()}
              className="bg-card w-full max-h-[88vh] rounded-t-3xl border-t border-border flex flex-col shadow-2xl igos-sheet-up"
            >
              {/* Mobile Drawer Grabber & Header */}
              <div className="px-4 py-3 border-b border-border/60 flex items-center justify-between shrink-0">
                <button
                  type="button"
                  onClick={onCloseDetail}
                  className="p-1.5 rounded-xl border border-border text-muted-foreground"
                >
                  <X className="w-4 h-4" />
                </button>
                <div className="w-10 h-1 rounded-full bg-muted-foreground/30 mx-auto" />
                <span className="text-xs font-bold text-foreground">التفاصيل الكاملة</span>
              </div>

              {/* Mobile Scrollable Detail Body */}
              <div className="flex-1 overflow-y-auto overscroll-contain p-4 text-right">
                {detailContent}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default MasterDetailLayout;
