"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { Send } from "lucide-react";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";

import { Sidebar } from "./components/Sidebar";
import { TopBar } from "./components/TopBar";
import { Footage } from "./components/Footage";
import { ChatCanvas } from "./components/ChatCanvas";
import { StartPanel } from "./components/StartPanel";
import { ProgressPanel } from "./components/ProgressPanel";
import { Dialog } from "./components/Dialog";
import { cn, eventTime } from "./components/utils";
import { api } from "./lib/api";
import type { Evidence, Hardware, Job, LogEntry, Message, Phase, Session, TimelineEvent } from "./lib/types";

type ThemeChoice = "system" | "light" | "dark";

const RUNNING = ["queued", "running", "cancelling"];
const timeStr = () => new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
const clockStr = () => new Date().toLocaleTimeString([], { hour12: false });

function phaseFrom(videoId: string | null | undefined, job?: Job | null): Phase {
  if (!videoId) return "start";
  if (job?.kind === "ingest" && RUNNING.includes(job.state)) return "ingesting";
  if (job?.kind === "ingest" && ["failed", "interrupted"].includes(job.state)) return "stopped";
  return "ready";
}

function latestEvidenceTimes(messages: Message[]): number[] {
  for (let i = messages.length - 1; i >= 0; i--) {
    const m = messages[i];
    if (m.sender === "iris" && m.evidence && m.evidence.length > 0) return m.evidence.map(e => e.timestamp);
  }
  return [];
}

function readStored<T>(key: string, fallback: T, parse: (raw: string) => T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw === null ? fallback : parse(raw);
  } catch {
    return fallback;
  }
}

export default function Dashboard() {
  const [mounted, setMounted] = useState(false);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null); // null: nothing open, "new": unsaved session
  const [phase, setPhase] = useState<Phase>("start");
  const [messages, setMessages] = useState<Message[]>([]);
  const [job, setJob] = useState<Job | null>(null);
  const [liveStatus, setLiveStatus] = useState("Idle");
  const [cancelling, setCancelling] = useState(false);
  const [videoPath, setVideoPath] = useState<string | null>(null);
  const [events, setEvents] = useState<TimelineEvent[]>([]);
  const [evidenceTimes, setEvidenceTimes] = useState<number[]>([]);
  const [hardware, setHardware] = useState<Hardware>({ cpu: 0, gpu: 0, vram: 0 });
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const [serverOnline, setServerOnline] = useState(false);
  const [isQuerying, setIsQuerying] = useState(false);
  const [query, setQuery] = useState("");

  const [formTitle, setFormTitle] = useState("");
  const [formVideo, setFormVideo] = useState("");
  const [startBusy, setStartBusy] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);
  const [recentPaths, setRecentPaths] = useState<string[]>([]);

  const [theme, setTheme] = useState<ThemeChoice>("system");
  const [autoScroll, setAutoScroll] = useState(true);
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Session | null>(null);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState("");
  const [tab, setTab] = useState<"footage" | "chat">("footage");
  const [toasts, setToasts] = useState<{ id: string; text: string }[]>([]);

  const [playing, setPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);

  const videoRef = useRef<HTMLVideoElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const logsEndRef = useRef<HTMLDivElement>(null);
  const queryRef = useRef<HTMLInputElement>(null);
  const renameRef = useRef<HTMLInputElement>(null);
  const phaseRef = useRef<Phase>("start");
  const messageCountRef = useRef(0);
  phaseRef.current = phase;
  messageCountRef.current = messages.length;

  const activeSession = sessions.find(s => s.id === activeId) ?? null;
  const realSessionId = activeId && activeId !== "new" ? activeId : null;

  const addLog = useCallback((text: string, type: LogEntry["type"] = "info") => {
    setLogs(prev => [...prev.slice(-99), { id: Math.random().toString(36).slice(2), text, type, time: clockStr() }]);
  }, []);

  const toast = useCallback((text: string) => {
    const id = Math.random().toString(36).slice(2);
    setToasts(prev => [...prev.slice(-2), { id, text }]);
    setTimeout(() => setToasts(prev => prev.filter(t => t.id !== id)), 3500);
  }, []);

  // ── Settings and theme ─────────────────────────────────────────────
  const applyTheme = useCallback((choice: ThemeChoice) => {
    const dark = choice === "dark" || (choice === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
    document.documentElement.dataset.theme = dark ? "dark" : "light";
  }, []);

  useEffect(() => {
    setTheme(readStored<ThemeChoice>("vidchain_theme", "system", r => (["light", "dark", "system"].includes(r) ? (r as ThemeChoice) : "system")));
    setAutoScroll(readStored("vidchain_autoscroll", true, r => r === "true"));
    setCollapsed(readStored("vidchain_collapsed", false, r => r === "true"));
    setRecentPaths(readStored<string[]>("vidchain_recent_paths", [], r => JSON.parse(r)));
    setMounted(true);
  }, []);

  useEffect(() => {
    if (!mounted) return;
    localStorage.setItem("vidchain_theme", theme);
    applyTheme(theme);
    if (theme !== "system") return;
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const listener = () => applyTheme("system");
    media.addEventListener("change", listener);
    return () => media.removeEventListener("change", listener);
  }, [theme, mounted, applyTheme]);

  useEffect(() => { if (mounted) localStorage.setItem("vidchain_autoscroll", String(autoScroll)); }, [autoScroll, mounted]);
  useEffect(() => { if (mounted) localStorage.setItem("vidchain_collapsed", String(collapsed)); }, [collapsed, mounted]);

  // ── Loading ────────────────────────────────────────────────────────
  const fetchEvents = useCallback(async (videoId: string) => {
    try {
      const res = await fetch(api(`/api/knowledge/${videoId}`));
      if (!res.ok) { setEvents([]); return; }
      const data = await res.json();
      const timeline: TimelineEvent[] = Array.isArray(data.timeline) ? data.timeline : [];
      setEvents([...timeline].sort((a, b) => eventTime(a) - eventTime(b)));
    } catch {
      setEvents([]);
    }
  }, []);

  const resetVideo = () => {
    setVideoPath(null); setEvents([]); setEvidenceTimes([]); setCurrentTime(0); setDuration(0); setPlaying(false);
  };

  const loadSession = useCallback(async (id: string) => {
    setMobileOpen(false);
    try {
      const res = await fetch(api(`/api/sessions/${id}`));
      if (!res.ok) { addLog("That session could not be opened.", "error"); return; }
      const data = await res.json();
      const msgs: Message[] = data.messages ?? [];
      setActiveId(id);
      localStorage.setItem("vidchain_active_session", id);
      setMessages(msgs);
      setJob(data.job ?? null);
      setCancelling(data.job?.state === "cancelling");
      setIsQuerying(msgs.length > 0 && msgs[msgs.length - 1].sender === "user" && data.job?.kind === "query" && RUNNING.includes(data.job?.state));
      setPhase(phaseFrom(data.video_id, data.job));
      resetVideo();
      setVideoPath(data.video_path ?? null);
      setEvidenceTimes(latestEvidenceTimes(msgs));
      setTab("footage");
      if (data.video_id) void fetchEvents(data.video_id);
    } catch {
      addLog("Couldn't reach the server.", "error");
    }
  }, [addLog, fetchEvents]);

  const fetchSessions = useCallback(async () => {
    try {
      const res = await fetch(api("/api/sessions"));
      if (!res.ok) return;
      const data = await res.json();
      const list: Session[] = data.sessions ?? [];
      setSessions(list);
      return list;
    } catch {
      return undefined;
    }
  }, []);

  useEffect(() => {
    if (!mounted) return;
    (async () => {
      const list = await fetchSessions();
      const saved = localStorage.getItem("vidchain_active_session");
      if (list && saved && list.some(s => s.id === saved)) await loadSession(saved);
    })();
    // Restore once after mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mounted]);

  // ── Server health and hardware ─────────────────────────────────────
  useEffect(() => {
    if (!mounted) return;
    const check = async () => {
      try { const res = await fetch(api("/api/health")); setServerOnline(res.ok); } catch { setServerOnline(false); }
    };
    void check();
    const i = setInterval(check, 5000);
    return () => clearInterval(i);
  }, [mounted]);

  useEffect(() => {
    if (!realSessionId) return;
    const pulse = async () => {
      try {
        const res = await fetch(api(`/api/sessions/${realSessionId}/status`));
        if (!res.ok) return;
        const data = await res.json();
        if (data.telemetry) setHardware({ cpu: data.telemetry.cpu_score || 0, gpu: data.telemetry.gpu_score || 0, vram: data.telemetry.vram_score || 0 });
      } catch { /* the health check already reports an unreachable server */ }
    };
    void pulse();
    const i = setInterval(pulse, 3000);
    return () => clearInterval(i);
  }, [realSessionId]);

  // ── Job state over server-sent events ──────────────────────────────
  const finishIngest = useCallback(async (id: string) => {
    try {
      const res = await fetch(api(`/api/sessions/${id}`));
      if (!res.ok) return;
      const data = await res.json();
      const msgs: Message[] = data.messages ?? [];
      setMessages(msgs);
      setSessions(prev => prev.map(s => (s.id === id ? { ...s, message_count: msgs.length, video_id: data.video_id } : s)));
      if (data.video_id) await fetchEvents(data.video_id);
      setPhase("ready");
      addLog("Analysis finished.", "success");
      toast("Analysis finished. You can ask questions now.");
      setTimeout(() => queryRef.current?.focus(), 150);
    } catch {
      addLog("The analysis finished but its results could not be loaded.", "error");
    }
  }, [addLog, fetchEvents, toast]);

  useEffect(() => {
    if (!realSessionId) return;
    const source = new EventSource(api(`/api/sessions/${realSessionId}/events`));
    source.onmessage = ev => {
      let payload: { job?: Job; status?: string };
      try { payload = JSON.parse(ev.data); } catch { return; }
      const j = payload.job;
      if (!j) return;
      setJob(j);
      setLiveStatus(payload.status ?? j.status ?? "Idle");
      setSessions(prev => prev.map(s => (s.id === realSessionId ? { ...s, job: j } : s)));
      if (j.kind !== "ingest") return;
      const before = phaseRef.current;
      if (RUNNING.includes(j.state)) {
        setCancelling(j.state === "cancelling");
        if (before !== "ingesting") setPhase("ingesting");
      } else if (j.state === "completed" && before === "ingesting") {
        void finishIngest(realSessionId);
      } else if (["failed", "interrupted"].includes(j.state) && before === "ingesting") {
        setCancelling(false);
        setPhase("stopped");
        addLog(j.state === "failed" ? "The analysis failed." : "The analysis was stopped.", j.state === "failed" ? "error" : "warn");
      }
    };
    return () => source.close();
  }, [realSessionId, finishIngest, addLog]);

  // Catch an answer that finished while the page was closed or reloaded.
  useEffect(() => {
    if (!isQuerying || !realSessionId) return;
    const i = setInterval(async () => {
      try {
        const res = await fetch(api(`/api/sessions/${realSessionId}`));
        if (!res.ok) return;
        const data = await res.json();
        const msgs: Message[] = data.messages ?? [];
        if (msgs.length > messageCountRef.current) {
          setMessages(msgs);
          setEvidenceTimes(latestEvidenceTimes(msgs));
          setIsQuerying(false);
        }
      } catch { /* retry on the next tick */ }
    }, 3000);
    return () => clearInterval(i);
  }, [isQuerying, realSessionId]);

  // ── Actions ────────────────────────────────────────────────────────
  const createNewSession = () => {
    setActiveId("new");
    localStorage.removeItem("vidchain_active_session");
    setMessages([]); setJob(null); setPhase("start"); setIsQuerying(false); setCancelling(false);
    setFormTitle(""); setFormVideo(""); setStartError(null);
    resetVideo();
    setMobileOpen(false);
  };

  const handleIngest = async () => {
    const source = formVideo.trim().replace(/^"(.*)"$/, "$1");
    if (!source || startBusy) return;
    setStartBusy(true);
    setStartError(null);
    try {
      let sessionId = realSessionId;
      let createdHere = false;
      if (!sessionId) {
        const created = await fetch(api("/api/sessions"), {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ title: formTitle.trim() || "Untitled session" }),
        });
        if (!created.ok) throw new Error("The session could not be created.");
        const data = await created.json();
        sessionId = data.id as string;
        createdHere = true;
        setSessions(prev => [{ ...data, message_count: 0 }, ...prev]);
        setActiveId(sessionId);
        localStorage.setItem("vidchain_active_session", sessionId);
      }
      const res = await fetch(api("/api/ingest"), {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ video_source: source, session_id: sessionId }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setStartError(typeof data.detail === "string" ? data.detail : "VidChain could not start the analysis.");
        if (createdHere && sessionId) {
          // Don't leave an empty session behind when the very first analysis is rejected.
          const orphan = sessionId;
          void fetch(api(`/api/sessions/${orphan}`), { method: "DELETE" }).catch(() => undefined);
          setSessions(prev => prev.filter(s => s.id !== orphan));
          setActiveId("new");
          localStorage.removeItem("vidchain_active_session");
        }
        return;
      }
      setVideoPath(data.video_path || source);
      setSessions(prev => prev.map(s => (s.id === sessionId ? { ...s, video_id: data.video_id } : s)));
      setFormVideo("");
      const recent = [source, ...recentPaths.filter(p => p !== source)].slice(0, 5);
      setRecentPaths(recent);
      localStorage.setItem("vidchain_recent_paths", JSON.stringify(recent));
      setLiveStatus("Starting…");
      setPhase("ingesting");
      addLog(`Analyzing ${source.split(/[/\\]/).pop()}`, "info");
    } catch (err) {
      setStartError(err instanceof Error && err.message ? err.message : "Couldn't reach the VidChain server.");
    } finally {
      setStartBusy(false);
    }
  };

  const handleStop = async () => {
    if (!realSessionId) return;
    setCancelling(true);
    try {
      await fetch(api(`/api/sessions/${realSessionId}/interrupt`), { method: "POST" });
      addLog("Stop requested.", "warn");
    } catch {
      setCancelling(false);
      toast("Couldn't reach the server to stop the analysis.");
    }
  };

  const handleResume = async () => {
    if (!realSessionId) return;
    try {
      const res = await fetch(api(`/api/sessions/${realSessionId}/resume`), { method: "POST" });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) { toast(typeof data.detail === "string" ? data.detail : "The analysis could not be resumed."); return; }
      setLiveStatus("Resuming…");
      setPhase("ingesting");
    } catch {
      toast("Couldn't reach the server.");
    }
  };

  const chooseAnother = () => {
    setPhase("start");
    setStartError(null);
  };

  const handleQuery = async (override?: string) => {
    const text = (override ?? query).trim();
    if (!text || isQuerying || phase !== "ready" || !realSessionId) return;
    setQuery("");
    setIsQuerying(true);
    setMessages(prev => [...prev, { id: `u-${Date.now()}`, sender: "user", text, timestamp: timeStr() }]);
    const reply = (m: Partial<Message> & { text: string }) =>
      setMessages(prev => [...prev, { id: `i-${Date.now()}`, sender: "iris", timestamp: timeStr(), ...m }]);
    try {
      const res = await fetch(api("/api/query"), {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: text, session_id: realSessionId, video_id: activeSession?.video_id }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const reason = typeof data.response === "string" ? data.response : typeof data.detail === "string" ? data.detail : "The question could not be answered.";
        addLog(`Question failed: ${data.detail ?? reason}`, "error");
        reply({ text: reason });
        return;
      }
      const evidence: Evidence[] = Array.isArray(data.evidence) ? data.evidence : [];
      reply({ text: data.response ?? "", confidence: data.confidence, snapshots: data.snapshots, evidence, grounded: data.grounded });
      setEvidenceTimes(evidence.map(e => e.timestamp));
      setSessions(prev => prev.map(s => (s.id === realSessionId ? { ...s, message_count: s.message_count + 2 } : s)));
    } catch {
      addLog("The server did not answer in time.", "error");
      reply({ text: "The server did not respond. Your question is saved, and the answer will appear here if it finishes." });
    } finally {
      setIsQuerying(false);
      setTimeout(() => queryRef.current?.focus(), 100);
    }
  };

  const seek = useCallback((seconds: number) => {
    const v = videoRef.current;
    if (!v) return;
    v.currentTime = seconds;
    setCurrentTime(seconds);
    if (window.innerWidth < 1024) setTab("footage");
    void v.play().catch(() => undefined);
  }, []);

  const confirmDelete = async () => {
    const target = deleteTarget;
    if (!target) return;
    setDeleteTarget(null);
    try {
      const res = await fetch(api(`/api/sessions/${target.id}`), { method: "DELETE" });
      if (!res.ok) throw new Error("failed");
      setSessions(prev => prev.filter(s => s.id !== target.id));
      if (activeId === target.id) {
        setActiveId(null); setMessages([]); setJob(null); setPhase("start"); resetVideo();
        localStorage.removeItem("vidchain_active_session");
      }
      toast("Session deleted.");
    } catch {
      toast("The session could not be deleted.");
    }
  };

  const commitRename = async () => {
    const id = renamingId;
    if (!id) return;
    const title = renameValue.trim() || "Untitled session";
    setRenamingId(null);
    setSessions(prev => prev.map(s => (s.id === id ? { ...s, title } : s)));
    try {
      await fetch(api(`/api/sessions/${id}`), { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ title }) });
    } catch {
      toast("The new name could not be saved.");
    }
  };

  const exportNotes = () => {
    const lines = messages.map(m => {
      const who = m.sender === "user" ? "You" : m.sender === "iris" ? "VidChain" : "Note";
      const evidence = (m.evidence ?? []).map(e => `- ${e.timestamp.toFixed(1)}s: ${e.text.replace(/^\[[\d.]+s\]\s*/, "")}`).join("\n");
      return `### ${who} (${m.timestamp})\n${m.text}${evidence ? `\n\nEvidence:\n${evidence}` : ""}`;
    });
    const blob = new Blob([`# ${activeSession?.title ?? "Video notes"}\n\n${lines.join("\n\n")}\n`], { type: "text/markdown" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${(activeSession?.title ?? "notes").replace(/[^\w-]+/g, "_")}.md`;
    a.click();
    URL.revokeObjectURL(a.href);
  };

  useEffect(() => { if (renamingId) renameRef.current?.focus(); }, [renamingId]);
  useEffect(() => { if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight; }, [messages, isQuerying]);
  useEffect(() => { if (autoScroll) logsEndRef.current?.scrollIntoView({ block: "nearest" }); }, [logs, autoScroll]);

  if (!mounted) return <div className="h-full bg-desk" />;

  const title = activeId === "new" ? "New session" : activeSession?.title ?? null;
  const askable = phase === "ready" && !isQuerying;

  return (
    <MotionConfig reducedMotion="user">
      <div className="flex h-full bg-desk text-ink">
        <Sidebar
          sessions={sessions} activeSessionId={activeId} collapsed={collapsed} setCollapsed={setCollapsed}
          mobileOpen={mobileOpen} closeMobile={() => setMobileOpen(false)}
          loadSession={loadSession} createSession={createNewSession}
          deleteSession={id => setDeleteTarget(sessions.find(s => s.id === id) ?? null)}
          startRename={s => { setRenamingId(s.id); setRenameValue(s.title); }}
          renamingId={renamingId} renameValue={renameValue} setRenameValue={setRenameValue}
          commitRename={commitRename} renameInputRef={renameRef}
        />

        <main className="flex min-w-0 flex-1 flex-col">
          <TopBar
            title={title} phase={phase} serverOnline={serverOnline} canExport={messages.length > 0}
            onExport={exportNotes} onOpenMenu={() => setMobileOpen(true)} onOpenSettings={() => setSettingsOpen(true)}
          />

          {phase === "start" && (
            <div className="min-h-0 flex-1 overflow-y-auto">
              <StartPanel
                title={formTitle} setTitle={setFormTitle} videoPath={formVideo} setVideoPath={setFormVideo}
                recentPaths={recentPaths} serverOnline={serverOnline} busy={startBusy} error={startError} onSubmit={handleIngest}
              />
            </div>
          )}

          {(phase === "ingesting" || phase === "stopped") && (
            <div className="min-h-0 flex-1 overflow-y-auto">
              <ProgressPanel
                mode={phase === "ingesting" ? "running" : "stopped"} status={liveStatus} job={job} hardware={hardware}
                cancelling={cancelling} onStop={handleStop} onResume={handleResume} onChooseAnother={chooseAnother}
              />
            </div>
          )}

          {phase === "ready" && (
            <>
              <div className="flex shrink-0 gap-1 border-b border-line px-4 py-2 lg:hidden" role="tablist" aria-label="View">
                {(["footage", "chat"] as const).map(t => (
                  <button key={t} type="button" role="tab" aria-selected={tab === t} onClick={() => setTab(t)}
                    className={cn("btn h-8 flex-1", tab === t ? "bg-ink text-desk" : "text-mute")}>
                    {t === "footage" ? "Footage" : "Conversation"}
                  </button>
                ))}
              </div>
              <div className="grid min-h-0 flex-1 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
                <div className={cn("min-h-0", tab === "footage" ? "block" : "hidden", "lg:block")}>
                  <Footage
                    videoPath={videoPath} videoRef={videoRef} playing={playing} setPlaying={setPlaying}
                    currentTime={currentTime} setCurrentTime={setCurrentTime} duration={duration} setDuration={setDuration}
                    events={events} evidenceTimes={evidenceTimes} onSeek={seek} hardware={hardware} logs={logs} logsEndRef={logsEndRef}
                  />
                </div>
                <div className={cn("min-h-0 flex-col border-line bg-sheet lg:border-l", tab === "chat" ? "flex" : "hidden", "lg:flex")}>
                  <ChatCanvas
                    messages={messages} isQuerying={isQuerying} liveStatus={liveStatus} scrollRef={scrollRef}
                    onSeek={seek} onShowEvidence={setEvidenceTimes}
                    copyMessage={t => { void navigator.clipboard.writeText(t); toast("Copied."); }}
                    onSuggest={t => void handleQuery(t)}
                  />
                  <form className="shrink-0 border-t border-line p-3 lg:p-4" onSubmit={e => { e.preventDefault(); void handleQuery(); }}>
                    <div className="mx-auto flex max-w-2xl items-center gap-2">
                      <label htmlFor="question" className="sr-only">Your question</label>
                      <input
                        id="question" ref={queryRef} className="field flex-1"
                        placeholder={isQuerying ? "Working on your last question…" : "Ask about this video"}
                        value={query} onChange={e => setQuery(e.target.value)} disabled={isQuerying} autoComplete="off"
                      />
                      <button type="submit" className="btn btn-primary h-10 w-10 px-0" disabled={!askable || !query.trim()} aria-label="Send question">
                        <Send className="size-4" aria-hidden />
                      </button>
                    </div>
                  </form>
                </div>
              </div>
            </>
          )}
        </main>

        <div className="pointer-events-none fixed bottom-4 right-4 z-50 flex flex-col gap-2" role="status" aria-live="polite">
          <AnimatePresence>
            {toasts.map(t => (
              <motion.div key={t.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
                className="rounded-md bg-ink px-4 py-2.5 text-sm text-desk shadow-lg">
                {t.text}
              </motion.div>
            ))}
          </AnimatePresence>
        </div>

        <Dialog open={deleteTarget !== null} title="Delete this session?" onClose={() => setDeleteTarget(null)}>
          <p className="mt-2 text-mute">
            “{deleteTarget?.title}” and the analysis of its video (searchable index, knowledge graph and timeline) will be removed. The video file stays where it is. This can't be undone.
          </p>
          <div className="mt-6 flex justify-end gap-3">
            <button type="button" className="btn btn-quiet" onClick={() => setDeleteTarget(null)}>Keep session</button>
            <button type="button" className="btn btn-danger" onClick={confirmDelete}>Delete session</button>
          </div>
        </Dialog>

        <Dialog open={settingsOpen} title="Settings" onClose={() => setSettingsOpen(false)}>
          <fieldset className="mt-4">
            <legend className="mb-2 text-sm font-semibold">Theme</legend>
            <div className="flex gap-2">
              {(["system", "light", "dark"] as const).map(t => (
                <button key={t} type="button" aria-pressed={theme === t} onClick={() => setTheme(t)}
                  className={cn("btn flex-1 capitalize", theme === t ? "bg-ink text-desk" : "btn-quiet")}>
                  {t}
                </button>
              ))}
            </div>
          </fieldset>
          <label className="mt-5 flex cursor-pointer items-center justify-between gap-4 text-sm">
            <span>
              <span className="block font-semibold">Follow the activity log</span>
              <span className="text-mute">Keep the newest entry in view.</span>
            </span>
            <input type="checkbox" className="size-5 accent-[var(--hl)]" checked={autoScroll} onChange={e => setAutoScroll(e.target.checked)} />
          </label>
          <div className="mt-6 flex justify-end">
            <button type="button" className="btn btn-primary" onClick={() => setSettingsOpen(false)}>Done</button>
          </div>
        </Dialog>
      </div>
    </MotionConfig>
  );
}
