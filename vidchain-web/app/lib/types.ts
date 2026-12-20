export type Sender = "user" | "iris" | "system";

export type Evidence = {
  text: string;
  timestamp: number;
  video_id: string;
  modalities: string[];
  relevance: number;
};

export type Snapshot = { timestamp: number; data: string };

export type Message = {
  id: string;
  sender: Sender;
  text: string;
  timestamp: string;
  video_id?: string | null;
  confidence?: number | null;
  snapshots?: Snapshot[] | null;
  evidence?: Evidence[] | null;
  grounded?: boolean | null;
};

export type Job = {
  state: string;
  kind?: string;
  status?: string;
  error?: string;
};

export type Session = {
  id: string;
  title: string;
  video_id?: string | null;
  message_count: number;
  job?: Job;
};

export type TimelineEvent = Record<string, unknown>;

/** start: choosing a video. ingesting: analysis running. stopped: failed or cancelled. ready: can ask questions. */
export type Phase = "start" | "ingesting" | "stopped" | "ready";

export type Hardware = { cpu: number; gpu: number; vram: number };

export type LogEntry = { id: string; text: string; type: "info" | "success" | "error" | "warn"; time: string };

export const VIDEO_EXTENSIONS = [".mp4", ".avi", ".mov", ".mkv", ".webm"];
