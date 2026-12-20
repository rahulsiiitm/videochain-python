"use client";

import React from "react";
import { Pencil, Plus, Trash2, PanelLeftClose, PanelLeftOpen, X } from "lucide-react";
import type { Session } from "../lib/types";
import { cn } from "./utils";

interface SidebarProps {
  sessions: Session[];
  activeSessionId: string | null;
  collapsed: boolean;
  setCollapsed: (v: boolean) => void;
  mobileOpen: boolean;
  closeMobile: () => void;
  loadSession: (id: string) => void;
  createSession: () => void;
  deleteSession: (id: string) => void;
  startRename: (session: Session) => void;
  renamingId: string | null;
  renameValue: string;
  setRenameValue: (v: string) => void;
  commitRename: () => void;
  renameInputRef: React.RefObject<HTMLInputElement | null>;
}

function jobLabel(s: Session): string | null {
  const state = s.job?.state;
  if (state === "running" || state === "queued") return s.job?.kind === "query" ? "Answering" : "Analyzing";
  if (state === "failed") return "Failed";
  if (state === "interrupted") return "Stopped";
  return null;
}

export function Sidebar(p: SidebarProps) {
  const collapsed = p.collapsed;
  return (
    <>
      {p.mobileOpen && <div className="fixed inset-0 z-30 bg-black/50 lg:hidden" onClick={p.closeMobile} aria-hidden />}
      <aside
        aria-label="Sessions"
        className={cn(
          "on-dark fixed inset-y-0 left-0 z-40 flex w-72 shrink-0 flex-col bg-side text-side-ink transition-transform lg:static lg:translate-x-0",
          p.mobileOpen ? "translate-x-0" : "-translate-x-full",
          collapsed ? "lg:w-16" : "lg:w-72"
        )}
      >
        <div className={cn("flex h-14 items-center px-4", collapsed ? "lg:justify-center" : "justify-between")}>
          <span className={cn("font-serif text-lg font-semibold tracking-tight", collapsed && "lg:hidden")}>VidChain</span>
          <button type="button" onClick={p.closeMobile} className="rounded p-1 text-side-mute hover:text-side-ink lg:hidden" aria-label="Close sessions">
            <X className="size-5" />
          </button>
        </div>

        <div className="px-3 pb-3">
          <button
            type="button"
            onClick={p.createSession}
            aria-label="New session"
            className={cn("btn btn-primary", collapsed ? "w-full lg:px-0" : "w-full")}
          >
            <Plus className="size-4" aria-hidden />
            <span className={cn(collapsed && "lg:hidden")}>New session</span>
          </button>
        </div>

        <nav className={cn("min-h-0 flex-1 overflow-y-auto px-2 pb-3", collapsed && "lg:hidden")}>
          {p.sessions.length === 0 && <p className="px-3 py-2 text-sm text-side-mute">Sessions you create will appear here.</p>}
          <ul className="space-y-0.5">
            {p.sessions.map(s => {
              const active = p.activeSessionId === s.id;
              const label = jobLabel(s);
              return (
                <li key={s.id} className="group relative">
                  {p.renamingId === s.id ? (
                    <input
                      ref={p.renameInputRef}
                      aria-label="Session name"
                      className="m-1 h-9 w-[calc(100%-0.5rem)] rounded-md bg-side-active px-3 text-sm text-side-ink"
                      value={p.renameValue}
                      onChange={e => p.setRenameValue(e.target.value)}
                      onBlur={p.commitRename}
                      onKeyDown={e => e.key === "Enter" && p.commitRename()}
                    />
                  ) : (
                    <button
                      type="button"
                      onClick={() => p.loadSession(s.id)}
                      aria-current={active ? "true" : undefined}
                      className={cn("flex w-full flex-col rounded-md px-3 py-2 pr-16 text-left hover:bg-side-active", active && "bg-side-active")}
                    >
                      <span className="truncate text-sm font-medium">{s.title}</span>
                      <span className="flex items-center gap-1.5 text-xs text-side-mute">
                        {label && <span className={cn("size-1.5 rounded-full", label === "Failed" ? "bg-bad" : label === "Stopped" ? "bg-side-mute" : "working bg-hl")} aria-hidden />}
                        {label ?? `${s.message_count} ${s.message_count === 1 ? "message" : "messages"}`}
                      </span>
                    </button>
                  )}
                  {p.renamingId !== s.id && (
                    <div className="absolute right-1 top-1/2 flex -translate-y-1/2 gap-0.5 opacity-0 focus-within:opacity-100 group-hover:opacity-100 [@media(hover:none)]:opacity-100">
                      <button type="button" onClick={() => p.startRename(s)} aria-label={`Rename ${s.title}`} className="rounded p-1.5 text-side-mute hover:text-side-ink">
                        <Pencil className="size-3.5" />
                      </button>
                      <button type="button" onClick={() => p.deleteSession(s.id)} aria-label={`Delete ${s.title}`} className="rounded p-1.5 text-side-mute hover:text-bad">
                        <Trash2 className="size-3.5" />
                      </button>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="mt-auto hidden border-t border-white/10 p-3 lg:block">
          <button
            type="button"
            onClick={() => p.setCollapsed(!collapsed)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className={cn("flex h-9 w-full items-center gap-2 rounded-md px-3 text-sm text-side-mute hover:bg-side-active hover:text-side-ink", collapsed && "justify-center px-0")}
          >
            {collapsed ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />}
            {!collapsed && "Collapse"}
          </button>
        </div>
      </aside>
    </>
  );
}
