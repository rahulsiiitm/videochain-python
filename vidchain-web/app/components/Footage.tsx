"use client";

import React, { useState } from "react";
import { Pause, Play, ChevronDown } from "lucide-react";
import { Timeline } from "./Timeline";
import { api } from "../lib/api";
import type { Hardware, LogEntry, TimelineEvent } from "../lib/types";
import { asText, cn, eventAt, formatTime } from "./utils";

interface FootageProps {
  videoPath: string | null;
  videoRef: React.RefObject<HTMLVideoElement | null>;
  playing: boolean;
  setPlaying: (v: boolean) => void;
  currentTime: number;
  setCurrentTime: (v: number) => void;
  duration: number;
  setDuration: (v: number) => void;
  events: TimelineEvent[];
  evidenceTimes: number[];
  onSeek: (seconds: number) => void;
  hardware: Hardware;
  logs: LogEntry[];
  logsEndRef: React.RefObject<HTMLDivElement | null>;
}

const READOUT: { key: string; label: string }[] = [
  { key: "scene_description", label: "Scene" },
  { key: "objects", label: "Objects" },
  { key: "audio", label: "Heard" },
  { key: "ocr", label: "On screen" },
  { key: "action", label: "Activity" },
  { key: "emotion", label: "Mood" },
];

export function Footage({
  videoPath, videoRef, playing, setPlaying, currentTime, setCurrentTime, duration, setDuration,
  events, evidenceTimes, onSeek, hardware, logs, logsEndRef,
}: FootageProps) {
  const [logOpen, setLogOpen] = useState(false);
  const here = eventAt(events, currentTime);
  const rows = here
    ? READOUT.map(r => ({ ...r, value: asText(here[r.key]) })).filter(r => r.value)
    : [];
  const camera = here ? asText(here.camera_motion) : "";
  if (camera && camera !== "static") rows.push({ key: "camera_motion", label: "Camera", value: camera });

  const toggle = () => {
    const v = videoRef.current;
    if (!v) return;
    if (v.paused) void v.play();
    else v.pause();
  };

  return (
    <section aria-label="Footage" className="flex h-full min-h-0 flex-col overflow-y-auto px-4 py-4 lg:px-6">
      <div className="overflow-hidden rounded-lg bg-stage">
        <div className="relative aspect-video">
          {videoPath ? (
            <video
              ref={videoRef}
              src={`${api("/api/media-stream")}?path=${encodeURIComponent(videoPath)}`}
              className="size-full object-contain"
              playsInline
              onClick={toggle}
              onTimeUpdate={e => setCurrentTime(e.currentTarget.currentTime)}
              onDurationChange={e => setDuration(e.currentTarget.duration)}
              onPlay={() => setPlaying(true)}
              onPause={() => setPlaying(false)}
            />
          ) : (
            <p className="absolute inset-0 grid place-items-center text-sm text-stage-ink/60">No video loaded</p>
          )}
        </div>
        <div className="on-dark flex items-center gap-3 px-3 py-2 text-stage-ink">
          <button
            type="button"
            onClick={toggle}
            aria-label={playing ? "Pause" : "Play"}
            className="grid size-8 place-items-center rounded-full bg-stage-ink/10 hover:bg-stage-ink/20"
          >
            {playing ? <Pause className="size-4" fill="currentColor" /> : <Play className="size-4 translate-x-px" fill="currentColor" />}
          </button>
          <span className="tnum text-sm">
            {formatTime(currentTime)} <span className="opacity-60">/ {formatTime(duration)}</span>
          </span>
        </div>
      </div>

      <div className="mt-3">
        <Timeline duration={duration} currentTime={currentTime} events={events} evidenceTimes={evidenceTimes} onSeek={onSeek} />
      </div>

      <div className="mt-5">
        <h2 className="text-sm font-semibold">What the sensors saw at {formatTime(currentTime)}</h2>
        {rows.length > 0 ? (
          <dl className="mt-2 grid grid-cols-[5.5rem_1fr] gap-x-3 gap-y-1.5 text-sm">
            {rows.map(r => (
              <React.Fragment key={r.key}>
                <dt className="text-mute">{r.label}</dt>
                <dd className="min-w-0 break-words">{r.value}</dd>
              </React.Fragment>
            ))}
          </dl>
        ) : (
          <p className="mt-2 text-sm text-mute">
            {events.length === 0 ? "The sensor timeline for this video has not loaded." : "Nothing was recorded at this moment."}
          </p>
        )}
      </div>

      <div className="mt-6 border-t border-line pt-3 text-sm">
        <div className="tnum flex flex-wrap items-center gap-x-5 gap-y-1 text-mute">
          <span>CPU {hardware.cpu}%</span>
          <span>GPU {hardware.gpu}%</span>
          <span>Memory {hardware.vram}%</span>
          <button
            type="button"
            onClick={() => setLogOpen(o => !o)}
            aria-expanded={logOpen}
            className="ml-auto flex items-center gap-1 rounded text-mute hover:text-ink"
          >
            Activity log
            <ChevronDown className={cn("size-4 transition-transform", logOpen && "rotate-180")} />
          </button>
        </div>
        {logOpen && (
          <ul className="tnum mt-2 max-h-40 overflow-y-auto rounded-md bg-sheet p-2 text-xs" aria-live="polite">
            {logs.length === 0 && <li className="text-mute">Nothing yet.</li>}
            {logs.slice(-100).map(l => (
              <li key={l.id} className={cn("py-0.5", l.type === "error" && "text-bad", l.type === "success" && "text-ok", l.type !== "error" && l.type !== "success" && "text-mute")}>
                <span className="opacity-70">{l.time}</span> {l.text}
              </li>
            ))}
            <div ref={logsEndRef} />
          </ul>
        )}
      </div>
    </section>
  );
}
