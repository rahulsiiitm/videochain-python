"use client";

import React, { useMemo, useRef, useState } from "react";
import type { TimelineEvent } from "../lib/types";
import { asText, eventAt, eventTime, formatTime } from "./utils";

interface TimelineProps {
  /** Video length in seconds. Falls back to the last event time until the video reports it. */
  duration: number;
  currentTime: number;
  events: TimelineEvent[];
  /** Moments cited by the answer being looked at. */
  evidenceTimes: number[];
  onSeek: (seconds: number) => void;
}

const BINS = 96;

/** Where things happen in the video: bar height is how many sensor events fall in that slice,
 *  amber ticks are the moments an answer cites, and the line is the playhead. */
export function Timeline({ duration, currentTime, events, evidenceTimes, onSeek }: TimelineProps) {
  const trackRef = useRef<HTMLDivElement>(null);
  const dragging = useRef(false);
  const [hover, setHover] = useState<number | null>(null);

  const span = useMemo(() => {
    if (duration > 0) return duration;
    return events.reduce((max, e) => Math.max(max, eventTime(e)), 0) || 1;
  }, [duration, events]);

  const bars = useMemo(() => {
    const counts = new Array<number>(BINS).fill(0);
    for (const e of events) {
      const bin = Math.min(BINS - 1, Math.floor((eventTime(e) / span) * BINS));
      counts[Math.max(0, bin)] += 1;
    }
    const peak = Math.max(1, ...counts);
    return counts.map(c => c / peak);
  }, [events, span]);

  const timeFromPointer = (clientX: number) => {
    const rect = trackRef.current?.getBoundingClientRect();
    if (!rect || rect.width === 0) return 0;
    return Math.min(span, Math.max(0, ((clientX - rect.left) / rect.width) * span));
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    const step = e.shiftKey ? 1 : 5;
    if (e.key === "ArrowRight") onSeek(Math.min(span, currentTime + step));
    else if (e.key === "ArrowLeft") onSeek(Math.max(0, currentTime - step));
    else if (e.key === "Home") onSeek(0);
    else if (e.key === "End") onSeek(span);
    else return;
    e.preventDefault();
  };

  const hoverEvent = hover !== null ? eventAt(events, hover) : null;
  const hoverText = hoverEvent
    ? asText(hoverEvent.scene_description) || asText(hoverEvent.objects) || asText(hoverEvent.audio)
    : "";
  const pct = (t: number) => `${Math.min(100, Math.max(0, (t / span) * 100))}%`;

  return (
    <div className="relative select-none pt-2">
      {hover !== null && (
        <div
          className="pointer-events-none absolute bottom-full z-10 mb-1 max-w-64 -translate-x-1/2 rounded-md bg-ink px-2.5 py-1.5 text-xs text-desk shadow-lg"
          style={{ left: `clamp(8rem, ${pct(hover)}, calc(100% - 8rem))` }}
        >
          <span className="tnum font-semibold">{formatTime(hover)}</span>
          {hoverText && <span className="mt-0.5 block line-clamp-2 opacity-80">{hoverText}</span>}
        </div>
      )}

      <div
        ref={trackRef}
        role="slider"
        tabIndex={0}
        aria-label="Video position"
        aria-valuemin={0}
        aria-valuemax={Math.round(span)}
        aria-valuenow={Math.round(currentTime)}
        aria-valuetext={`${formatTime(currentTime)} of ${formatTime(span)}`}
        onKeyDown={onKeyDown}
        onPointerDown={e => {
          dragging.current = true;
          e.currentTarget.setPointerCapture(e.pointerId);
          onSeek(timeFromPointer(e.clientX));
        }}
        onPointerMove={e => {
          setHover(timeFromPointer(e.clientX));
          if (dragging.current) onSeek(timeFromPointer(e.clientX));
        }}
        onPointerUp={() => { dragging.current = false; }}
        onPointerLeave={() => setHover(null)}
        className="relative h-14 touch-none rounded-md border border-line bg-sheet"
      >
        <div className="absolute inset-x-1 bottom-1 top-3 flex items-end gap-px">
          {bars.map((height, i) => (
            <div
              key={i}
              className="flex-1 rounded-[1px] bg-mute/35"
              style={{ height: `${Math.max(6, height * 100)}%` }}
            />
          ))}
        </div>

        {evidenceTimes.map((t, i) => (
          <div key={`${t}-${i}`} className="pointer-events-none absolute inset-y-0 w-0" style={{ left: pct(t) }}>
            <div className="absolute inset-y-0 -translate-x-1/2 w-[3px] rounded-full bg-hl" />
            <div className="absolute -top-1 left-0 size-2.5 -translate-x-1/2 rounded-full bg-hl ring-2 ring-sheet" />
          </div>
        ))}

        <div className="pointer-events-none absolute inset-y-0 w-0" style={{ left: pct(currentTime) }}>
          <div className="absolute inset-y-[-3px] -translate-x-1/2 w-0.5 bg-ink" />
        </div>
      </div>

      <div className="tnum mt-1.5 flex justify-between text-xs text-mute">
        <span>0:00</span>
        {evidenceTimes.length > 0 && (
          <span className="flex items-center gap-1.5">
            <span className="inline-block size-2 rounded-full bg-hl" />
            {evidenceTimes.length === 1 ? "1 cited moment" : `${evidenceTimes.length} cited moments`}
          </span>
        )}
        <span>{formatTime(span)}</span>
      </div>
    </div>
  );
}
