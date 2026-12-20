import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import type { TimelineEvent } from "../lib/types";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function eventTime(e: TimelineEvent): number {
  for (const key of ["time", "current_time", "timestamp"]) {
    const value = Number(e[key]);
    if (Number.isFinite(value)) return value;
  }
  return 0;
}

/** 83.4 -> "1:23" */
export function formatTime(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) return "0:00";
  const total = Math.floor(seconds);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  return h > 0
    ? `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`
    : `${m}:${String(s).padStart(2, "0")}`;
}

/** The latest event at or before time t. Events must be sorted by time. */
export function eventAt(events: TimelineEvent[], t: number): TimelineEvent | null {
  if (events.length === 0) return null;
  let lo = 0;
  let hi = events.length - 1;
  let found = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (eventTime(events[mid]) <= t) {
      found = mid;
      lo = mid + 1;
    } else {
      hi = mid - 1;
    }
  }
  return found === -1 ? events[0] : events[found];
}

export function asText(value: unknown): string {
  if (value === null || value === undefined) return "";
  if (Array.isArray(value)) return value.map(String).join(", ");
  const text = String(value).trim();
  return ["n/a", "none", "None"].includes(text) ? "" : text;
}
