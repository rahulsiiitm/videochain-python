"use client";

import React, { useState } from "react";
import { VIDEO_EXTENSIONS } from "../lib/types";

interface StartPanelProps {
  title: string;
  setTitle: (v: string) => void;
  videoPath: string;
  setVideoPath: (v: string) => void;
  recentPaths: string[];
  serverOnline: boolean;
  busy: boolean;
  error: string | null;
  onSubmit: () => void;
}

export function StartPanel({ title, setTitle, videoPath, setVideoPath, recentPaths, serverOnline, busy, error, onSubmit }: StartPanelProps) {
  const [touched, setTouched] = useState(false);
  const trimmed = videoPath.trim().replace(/^"(.*)"$/, "$1");
  const extensionOk = VIDEO_EXTENSIONS.some(ext => trimmed.toLowerCase().endsWith(ext));
  const showExtensionError = touched && trimmed.length > 0 && !extensionOk;
  const canSubmit = serverOnline && !busy && trimmed.length > 0 && extensionOk;

  return (
    <div className="mx-auto flex h-full w-full max-w-xl flex-col justify-center px-5 py-8">
      <h2 className="font-serif text-3xl font-semibold leading-tight">Which video should we look at?</h2>
      <p className="mt-2 max-w-md text-mute">
        VidChain watches it once, noting objects, speech, on-screen text and scenes. After that you can ask questions and check each answer against the footage.
      </p>

      <form
        className="mt-8 space-y-5"
        onSubmit={e => {
          e.preventDefault();
          setTouched(true);
          if (canSubmit) onSubmit();
        }}
      >
        <div>
          <label htmlFor="video-path" className="mb-1.5 block text-sm font-semibold">Video file</label>
          <input
            id="video-path"
            data-autofocus
            className="field"
            placeholder="C:\Videos\interview.mp4"
            value={videoPath}
            onChange={e => setVideoPath(e.target.value)}
            onBlur={() => setTouched(true)}
            aria-describedby="video-path-help"
            aria-invalid={showExtensionError}
            autoComplete="off"
            spellCheck={false}
          />
          <p id="video-path-help" className={showExtensionError ? "mt-1.5 text-sm text-bad" : "mt-1.5 text-sm text-mute"}>
            {showExtensionError
              ? `Use a ${VIDEO_EXTENSIONS.join(", ")} file.`
              : "The full path on the computer running VidChain. The file is read in place and never uploaded."}
          </p>
          {recentPaths.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-2">
              {recentPaths.map(path => (
                <button key={path} type="button" onClick={() => setVideoPath(path)} className="btn btn-quiet h-auto max-w-full py-1 text-sm font-normal" title={path}>
                  <span className="truncate">{path.split(/[/\\]/).pop()}</span>
                </button>
              ))}
            </div>
          )}
        </div>

        <div>
          <label htmlFor="session-title" className="mb-1.5 block text-sm font-semibold">
            Session name <span className="font-normal text-mute">(optional)</span>
          </label>
          <input id="session-title" className="field" placeholder="Lobby camera, Tuesday" value={title} onChange={e => setTitle(e.target.value)} />
        </div>

        {!serverOnline && (
          <p className="rounded-md bg-bad-soft px-3 py-2 text-sm text-bad" role="alert">
            Can't reach the VidChain server. Start it with <code>vidchain-serve</code>, then try again.
          </p>
        )}
        {error && serverOnline && (
          <p className="rounded-md bg-bad-soft px-3 py-2 text-sm text-bad" role="alert">{error}</p>
        )}

        <button type="submit" className="btn btn-primary h-11 px-6" disabled={busy || !serverOnline}>
          {busy ? "Starting…" : "Analyze video"}
        </button>
        <p className="text-sm text-mute">Long videos can take a while. You can leave this page and come back.</p>
      </form>
    </div>
  );
}
