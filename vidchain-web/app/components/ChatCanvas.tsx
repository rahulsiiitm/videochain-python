"use client";

import React, { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Check, Copy, Info } from "lucide-react";
import type { Evidence, Message } from "../lib/types";
import { formatTime } from "./utils";

interface ChatCanvasProps {
  messages: Message[];
  isQuerying: boolean;
  liveStatus: string;
  scrollRef: React.RefObject<HTMLDivElement | null>;
  onSeek: (seconds: number) => void;
  onShowEvidence: (times: number[]) => void;
  copyMessage: (text: string) => void;
  onSuggest: (text: string) => void;
}

const SUGGESTIONS = [
  "Summarize this video",
  "What text appears on screen?",
  "Who speaks, and what do they say?",
  "When does something change in the scene?",
];

function Citations({ text, onSeek }: { text: string; onSeek: (s: number) => void }) {
  return (
    <>
      {text.split(/(\[[\d.]+s\])/g).map((part, i) => {
        const m = part.match(/^\[([\d.]+)s\]$/);
        if (!m) return part;
        const t = parseFloat(m[1]);
        return (
          <button key={i} type="button" className="cite mx-0.5 align-baseline" onClick={() => onSeek(t)} aria-label={`Jump to ${formatTime(t)}`}>
            {formatTime(t)}
          </button>
        );
      })}
    </>
  );
}

function withCitations(children: React.ReactNode, onSeek: (s: number) => void) {
  return React.Children.map(children, c => (typeof c === "string" ? <Citations text={c} onSeek={onSeek} /> : c));
}

function Report({ content, onSeek }: { content: string; onSeek: (s: number) => void }) {
  return (
    <div className="report font-serif text-[16px] leading-[1.65] break-words">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          p: ({ children }) => <p>{withCitations(children, onSeek)}</p>,
          li: ({ children }) => <li className="my-1">{withCitations(children, onSeek)}</li>,
          ul: ({ children }) => <ul className="mb-3 list-disc pl-5">{children}</ul>,
          ol: ({ children }) => <ol className="mb-3 list-decimal pl-5">{children}</ol>,
          h1: ({ children }) => <h3 className="mb-2 mt-5 font-sans text-base font-semibold first:mt-0">{children}</h3>,
          h2: ({ children }) => <h3 className="mb-2 mt-5 font-sans text-base font-semibold first:mt-0">{children}</h3>,
          h3: ({ children }) => <h4 className="mb-1.5 mt-4 font-sans text-sm font-semibold first:mt-0">{children}</h4>,
          a: ({ children, href }) => <a href={href} className="underline underline-offset-2" target="_blank" rel="noreferrer">{children}</a>,
          code: ({ children }) => <code className="rounded bg-desk px-1 py-0.5 font-sans text-[13px]">{children}</code>,
          pre: ({ children }) => <pre className="mb-3 overflow-x-auto whitespace-pre-wrap rounded-md bg-desk p-3 font-sans text-[13px]">{children}</pre>,
          table: ({ children }) => <div className="mb-3 overflow-x-auto"><table className="w-full border-collapse font-sans text-sm">{children}</table></div>,
          th: ({ children }) => <th className="border-b border-line px-2 py-1 text-left font-semibold">{children}</th>,
          td: ({ children }) => <td className="border-b border-line px-2 py-1">{children}</td>,
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}

function EvidenceBlock({ msg, onSeek, onShowEvidence }: { msg: Message; onSeek: (s: number) => void; onShowEvidence: (t: number[]) => void }) {
  const [all, setAll] = useState(false);
  const evidence: Evidence[] = msg.evidence ?? [];
  const shown = all ? evidence : evidence.slice(0, 3);
  const grounded = msg.grounded ?? evidence.length > 0;
  const strength = msg.confidence != null ? Math.round(msg.confidence) : null;

  return (
    <div className="mt-4 border-t border-line pt-3 font-sans text-sm">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
        {grounded ? (
          <span className="flex items-center gap-1.5 font-semibold">
            <Check className="size-4 text-ok" aria-hidden />
            Backed by {evidence.length} {evidence.length === 1 ? "moment" : "moments"} in the footage
          </span>
        ) : (
          <span className="flex items-center gap-1.5 font-semibold text-bad">
            <Info className="size-4" aria-hidden />
            No supporting footage found
          </span>
        )}
        {strength !== null && grounded && (
          <span className="flex items-center gap-2 text-mute" title="How closely the retrieved footage matches your question. It is not the chance that the answer is correct.">
            Match strength
            <span className="h-1.5 w-16 overflow-hidden rounded-full bg-line" aria-hidden>
              <span className="block h-full bg-ink" style={{ width: `${strength}%` }} />
            </span>
            <span className="tnum text-ink">{strength}</span>
          </span>
        )}
        {evidence.length > 0 && (
          <button type="button" className="ml-auto rounded text-ink underline underline-offset-2 hover:no-underline" onClick={() => onShowEvidence(evidence.map(e => e.timestamp))}>
            Show on timeline
          </button>
        )}
      </div>

      {shown.length > 0 && (
        <ul className="mt-2 space-y-1.5">
          {shown.map((e, i) => (
            <li key={`${e.timestamp}-${i}`} className="flex items-start gap-2">
              <button type="button" className="cite mt-0.5 shrink-0" onClick={() => onSeek(e.timestamp)} aria-label={`Jump to ${formatTime(e.timestamp)}`}>
                {formatTime(e.timestamp)}
              </button>
              <span className="min-w-0 text-mute">
                <span className="line-clamp-2 text-ink">{e.text.replace(/^\[[\d.]+s\]\s*/, "").replace(/ \| /g, "; ")}</span>
                {e.modalities.length > 0 && <span className="text-xs">Seen through {e.modalities.join(", ")}</span>}
              </span>
            </li>
          ))}
        </ul>
      )}
      {evidence.length > 3 && (
        <button type="button" className="mt-2 rounded text-mute underline underline-offset-2 hover:text-ink" onClick={() => setAll(a => !a)}>
          {all ? "Show fewer" : `Show all ${evidence.length}`}
        </button>
      )}

      {msg.snapshots && msg.snapshots.length > 0 && (
        <div className="mt-3 flex gap-2 overflow-x-auto">
          {msg.snapshots.map((s, i) => (
            <button key={i} type="button" onClick={() => onSeek(s.timestamp)} className="group relative shrink-0 overflow-hidden rounded-md border border-line" aria-label={`Frame at ${formatTime(s.timestamp)}`}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={`data:image/jpeg;base64,${s.data}`} alt={`Frame at ${formatTime(s.timestamp)}`} className="h-20 w-auto" />
              <span className="tnum absolute bottom-0 left-0 bg-ink/80 px-1.5 text-xs text-desk">{formatTime(s.timestamp)}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

export function ChatCanvas({ messages, isQuerying, liveStatus, scrollRef, onSeek, onShowEvidence, copyMessage, onSuggest }: ChatCanvasProps) {
  return (
    <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto px-4 py-5 lg:px-6" role="log" aria-live="polite" aria-label="Conversation">
      <div className="mx-auto max-w-2xl space-y-6">
        {messages.map(msg => {
          if (msg.sender === "system") {
            return (
              <p key={msg.id} className="flex items-center justify-center gap-2 text-center text-sm text-mute">
                <Check className="size-4 shrink-0 text-ok" aria-hidden />
                {msg.text}
              </p>
            );
          }
          if (msg.sender === "user") {
            return (
              <div key={msg.id} className="flex justify-end">
                <p className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl rounded-br-sm bg-ink px-4 py-2.5 text-desk">{msg.text}</p>
              </div>
            );
          }
          const hasEvidence = msg.evidence !== undefined && msg.evidence !== null;
          return (
            <article key={msg.id} className="group relative">
              <Report content={msg.text} onSeek={onSeek} />
              {hasEvidence && <EvidenceBlock msg={msg} onSeek={onSeek} onShowEvidence={onShowEvidence} />}
              <div className="mt-2 flex items-center gap-3 text-xs text-mute">
                <span className="tnum">{msg.timestamp}</span>
                <button
                  type="button"
                  onClick={() => copyMessage(msg.text)}
                  className="flex items-center gap-1 rounded opacity-0 hover:text-ink focus-visible:opacity-100 group-hover:opacity-100 [@media(hover:none)]:opacity-100"
                >
                  <Copy className="size-3.5" aria-hidden />
                  Copy
                </button>
              </div>
            </article>
          );
        })}

        {!messages.some(m => m.sender !== "system") && !isQuerying && (
          <div className="pt-2">
            <h2 className="font-serif text-xl font-semibold">Ask about this video</h2>
            <p className="mt-1 text-mute">Answers cite the moments they come from, so you can check each one against the footage.</p>
            <div className="mt-4 flex flex-wrap gap-2">
              {SUGGESTIONS.map(s => (
                <button key={s} type="button" onClick={() => onSuggest(s)} className="btn btn-quiet h-auto whitespace-normal py-1.5 text-left font-normal">
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {isQuerying && (
          <div className="flex items-center gap-2 text-mute">
            <span className="working inline-block size-2 rounded-full bg-hl" aria-hidden />
            <span className="text-sm">{liveStatus && liveStatus !== "Idle" ? liveStatus : "Working on your question"}</span>
          </div>
        )}
      </div>
    </div>
  );
}

