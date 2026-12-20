"use client";

import React from "react";
import { Download, Menu, Settings } from "lucide-react";
import { cn } from "./utils";

interface TopBarProps {
  title: string | null;
  phase: string;
  serverOnline: boolean;
  canExport: boolean;
  onExport: () => void;
  onOpenMenu: () => void;
  onOpenSettings: () => void;
}

export function TopBar({ title, phase, serverOnline, canExport, onExport, onOpenMenu, onOpenSettings }: TopBarProps) {
  return (
    <header className="flex h-14 shrink-0 items-center gap-3 border-b border-line px-4 lg:px-6">
      <button type="button" onClick={onOpenMenu} aria-label="Open sessions" className="rounded p-1.5 text-mute hover:text-ink lg:hidden">
        <Menu className="size-5" />
      </button>
      <h1 className="min-w-0 flex-1 truncate font-serif text-lg font-semibold">
        {title ?? "VidChain"}
      </h1>
      <span className="flex items-center gap-2 text-sm text-mute" role="status">
        <span className={cn("size-2 rounded-full", serverOnline ? "bg-ok" : "bg-bad")} aria-hidden />
        <span className="hidden sm:inline">{serverOnline ? "Server connected" : "Server not reachable"}</span>
        <span className="sm:hidden sr-only">{serverOnline ? "Server connected" : "Server not reachable"}</span>
      </span>
      {phase === "ready" && canExport && (
        <button type="button" onClick={onExport} className="btn btn-quiet">
          <Download className="size-4" aria-hidden />
          <span className="hidden sm:inline">Export notes</span>
          <span className="sr-only sm:hidden">Export notes</span>
        </button>
      )}
      <button type="button" onClick={onOpenSettings} aria-label="Settings" className="rounded p-2 text-mute hover:text-ink">
        <Settings className="size-5" />
      </button>
    </header>
  );
}
