"use client";

import React from "react";
import type { Hardware, Job } from "../lib/types";
import { cn, formatTime } from "./utils";

const SENSORS: { node: string; label: string }[] = [
  { node: "AdaptiveKeyframeNode", label: "Picking frames that changed" },
  { node: "YoloNode", label: "Detecting objects" },
  { node: "TrackerNode", label: "Following movement" },
  { node: "WhisperNode", label: "Listening for speech" },
  { node: "LlavaNode", label: "Describing the scene" },
  { node: "OcrNode", label: "Reading on-screen text" },
  { node: "EmotionNode", label: "Reading expressions" },
  { node: "ActionNode", label: "Recognizing activity" },
];

function parse(status: string): { node: string | null; time: number | null } {
  const m = status.match(/^\[(\w+)\]\s+Analyzing at ([\d.]+)s/);
  return m ? { node: m[1], time: parseFloat(m[2]) } : { node: null, time: null };
}

interface ProgressPanelProps {
  mode: "running" | "stopped";
  status: string;
  job: Job | null;
  hardware: Hardware;
  cancelling: boolean;
  onStop: () => void;
  onResume: () => void;
  onChooseAnother: () => void;
}

export function ProgressPanel({ mode, status, job, hardware, cancelling, onStop, onResume, onChooseAnother }: ProgressPanelProps) {
  const { node, time } = parse(status);

  if (mode === "stopped") {
    const failed = job?.state === "failed";
    return (
      <div className="mx-auto flex h-full w-full max-w-xl flex-col justify-center px-5 py-8">
        <h2 className="font-serif text-3xl font-semibold leading-tight">
          {failed ? "The analysis failed" : "The analysis was stopped"}
        </h2>
        <p className="mt-2 max-w-md text-mute">
          {failed
            ? "Nothing is lost: you can retry from the start with the same video."
            : "You stopped it before it finished. Resume to run it again with the same video."}
        </p>
        {job?.error && (
          failed ? (
            <p className="mt-4 rounded-md bg-bad-soft px-3 py-2 text-sm text-bad break-words" role="alert">{job.error}</p>
          ) : (
            <p className="mt-4 text-sm text-mute break-words">{job.error}</p>
          )
        )}
        <div className="mt-6 flex flex-wrap gap-3">
          <button type="button" className="btn btn-primary h-11 px-6" onClick={onResume}>
            {failed ? "Try again" : "Resume analysis"}
          </button>
          <button type="button" className="btn btn-quiet h-11 px-5" onClick={onChooseAnother}>
            Choose another video
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto flex h-full w-full max-w-xl flex-col justify-center px-5 py-8">
      <h2 className="font-serif text-3xl font-semibold leading-tight">Watching the video</h2>
      <p className="mt-2 text-mute tnum" role="status" aria-live="polite">
        {cancelling
          ? "Stopping after the current step…"
          : time !== null
            ? `Now at ${formatTime(time)} in the footage.`
            : status && status !== "Idle" ? status : "Getting ready…"}
      </p>

      <ul className="mt-6 space-y-2">
        {SENSORS.filter(s => s.node === node || ["AdaptiveKeyframeNode", "YoloNode", "TrackerNode", "WhisperNode", "LlavaNode", "OcrNode"].includes(s.node)).map(s => {
          const active = s.node === node;
          return (
            <li key={s.node} className={cn("flex items-center gap-3 text-sm", active ? "font-semibold" : "text-mute")}>
              <span className={cn("size-2 rounded-full", active ? "working bg-hl" : "bg-line")} aria-hidden />
              {s.label}
            </li>
          );
        })}
      </ul>

      <p className="tnum mt-6 text-sm text-mute">
        CPU {hardware.cpu}%, GPU {hardware.gpu}%, memory {hardware.vram}%
      </p>

      <div className="mt-6">
        <button type="button" className="btn btn-quiet h-11 px-5" onClick={onStop} disabled={cancelling}>
          {cancelling ? "Stopping…" : "Stop analysis"}
        </button>
      </div>
    </div>
  );
}
