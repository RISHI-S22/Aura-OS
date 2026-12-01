"use client";

import React, { useEffect, useRef, useState } from "react";

export default function HomePage() {
  const [command, setCommand] = useState("");
  const [liveMode, setLiveMode] = useState(false);
  const [recording, setRecording] = useState(false);
  const [events, setEvents] = useState<any[]>([]);
  const [pendingSessionId, setPendingSessionId] = useState<string | null>(null);
  const [modelInfo, setModelInfo] = useState<{ model_chain: string[]; providers: Record<string, boolean> } | null>(null);
  const [loading, setLoading] = useState(false);

  const voiceWsRef = useRef<WebSocket | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  useEffect(() => {
    fetch("http://127.0.0.1:8000/api/v1/models")
      .then((res) => res.json())
      .then((data) => setModelInfo(data))
      .catch(() => {});
  }, []);

  const handleDispatch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!command.trim()) return;
    setLoading(true);
    setEvents([]);
    setPendingSessionId(null);

    try {
      const ws = new WebSocket("ws://127.0.0.1:8000/ws/commands");
      ws.onopen = () => {
        ws.send(JSON.stringify({ command, live_mode: liveMode }));
      };
      ws.onmessage = (msg) => {
        const parsed = JSON.parse(msg.data);
        setEvents((prev) => [...prev, parsed]);
        if (parsed.event === "pending_approval") {
          setPendingSessionId(parsed.session_id);
        }
        if (["completed", "pending_approval", "error"].includes(parsed.event)) {
          setLoading(false);
          ws.close();
        }
      };
      ws.onerror = async () => {
        const res = await fetch("http://127.0.0.1:8000/api/v1/commands", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ command, live_mode: liveMode }),
        });
        const data = await res.json();
        setEvents([data]);
        if (data.status === "pending_approval") {
          setPendingSessionId(data.session_id);
        }
        setLoading(false);
      };
    } catch {
      setLoading(false);
    }
  };

  const inspectEndpoint = async (label: string, path: string, method: "GET" | "POST" = "GET") => {
    try {
      const res = await fetch(`http://127.0.0.1:8000${path}`, { method });
      const data = await res.json();
      setEvents([{ event: label, ...data }]);
    } catch {
      setEvents([{ event: "api_error", detail: `Failed to reach ${path}` }]);
    }
  };

  const startVoiceStream = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const ws = new WebSocket("ws://127.0.0.1:8000/ws/voice");
      const audioCtx = new AudioContext({ sampleRate: 16000 });
      const source = audioCtx.createMediaStreamSource(stream);
      const processor = audioCtx.createScriptProcessor(4096, 1, 1);

      ws.onmessage = (msg) => {
        const parsed = JSON.parse(msg.data);
        if (parsed.event !== "vad_speech") {
          setEvents((prev) => [...prev, parsed]);
          if (parsed.transcript) setCommand(parsed.transcript);
          ws.close();
        }
      };

      processor.onaudioprocess = (e) => {
        if (ws.readyState !== WebSocket.OPEN) return;
        const float32 = e.inputBuffer.getChannelData(0);
        const int16 = new Int16Array(float32.length);
        for (let i = 0; i < float32.length; i++) {
          const s = Math.max(-1, Math.min(1, float32[i]));
          int16[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
        }
        ws.send(int16.buffer);
      };

      source.connect(processor);
      processor.connect(audioCtx.destination);
      voiceWsRef.current = ws;
      audioCtxRef.current = audioCtx;
      streamRef.current = stream;
      setRecording(true);
    } catch {
      setEvents((prev) => [...prev, { event: "mic_error", detail: "Microphone access denied or unavailable" }]);
    }
  };

  const stopVoiceStream = () => {
    setRecording(false);
    streamRef.current?.getTracks().forEach((t) => t.stop());
    audioCtxRef.current?.close();
    if (voiceWsRef.current && voiceWsRef.current.readyState === WebSocket.OPEN) {
      voiceWsRef.current.send("FLUSH");
    }
  };

  const handleApproveAndResume = async () => {
    if (!pendingSessionId) return;
    setLoading(true);
    try {
      const res = await fetch(`http://127.0.0.1:8000/api/v1/sessions/${pendingSessionId}/resume`, {
        method: "POST",
      });
      const resumed = await res.json();
      setEvents((prev) => [...prev, { event: "resumed_completed", ...resumed }]);
      setPendingSessionId(null);
    } finally {
      setLoading(false);
    }
  };

  const activeProviders = modelInfo
    ? Object.entries(modelInfo.providers)
        .filter(([, enabled]) => enabled)
        .map(([name]) => name)
    : [];

  return (
    <main className="flex min-h-screen flex-col items-center justify-center p-8">
      <h1 className="text-5xl font-extrabold tracking-wider bg-gradient-to-r from-cyan-400 to-blue-500 bg-clip-text text-transparent mb-3">
        AURA
      </h1>
      <p className="text-neutral-400 mb-3">Autonomous Universal Reasoning Assistant — Live Execution Cockpit</p>

      {modelInfo && (
        <div className="mb-4 flex flex-wrap items-center justify-center gap-2 text-xs text-neutral-400">
          <span className="rounded border border-neutral-800 bg-neutral-900 px-2.5 py-1">
            Primary: <strong className="text-cyan-400">{modelInfo.model_chain[0]}</strong>
          </span>
          <span className="rounded border border-neutral-800 bg-neutral-900 px-2.5 py-1">
            Configured Providers: <strong className="text-emerald-400">{activeProviders.join(", ") || "ollama"}</strong>
          </span>
        </div>
      )}

      <div className="mb-6 flex flex-wrap items-center justify-center gap-2 text-xs">
        <button
          type="button"
          onClick={() => inspectEndpoint("learned_procedures", "/api/v1/memory/procedures")}
          className="rounded border border-neutral-800 bg-neutral-900 px-3 py-1.5 text-neutral-300 hover:border-cyan-500"
        >
          Learned Skills
        </button>
        <button
          type="button"
          onClick={() => inspectEndpoint("episodic_history", "/api/v1/history")}
          className="rounded border border-neutral-800 bg-neutral-900 px-3 py-1.5 text-neutral-300 hover:border-cyan-500"
        >
          Session History
        </button>
        <button
          type="button"
          onClick={() => inspectEndpoint("browser_reset", "/api/v1/browser/close", "POST")}
          className="rounded border border-neutral-800 bg-neutral-900 px-3 py-1.5 text-neutral-300 hover:border-rose-500"
        >
          Close Browser
        </button>
      </div>

      <form onSubmit={handleDispatch} className="w-full max-w-2xl space-y-3 mb-6">
        <div className="flex gap-2">
          <input
            type="text"
            value={command}
            onChange={(e) => setCommand(e.target.value)}
            placeholder="Enter an autonomous command or hold Speak..."
            className="flex-1 rounded-lg border border-neutral-800 bg-neutral-900 px-4 py-3 text-white focus:border-cyan-500 focus:outline-none"
          />
          <button
            type="button"
            onMouseDown={startVoiceStream}
            onMouseUp={stopVoiceStream}
            className={`rounded-lg px-4 py-3 font-semibold text-white ${
              recording ? "bg-rose-600 animate-pulse" : "bg-neutral-800 hover:bg-neutral-700"
            }`}
          >
            {recording ? "Listening..." : "Hold Speak"}
          </button>
          <button
            type="submit"
            disabled={loading}
            className="rounded-lg bg-cyan-600 px-6 py-3 font-semibold text-white hover:bg-cyan-500 disabled:opacity-50"
          >
            {loading ? "Streaming..." : "Dispatch"}
          </button>
        </div>
        <label className="flex items-center gap-2 text-xs text-neutral-400 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={liveMode}
            onChange={(e) => setLiveMode(e.target.checked)}
            className="rounded border-neutral-700 bg-neutral-900 text-cyan-500"
          />
          Enable Live OS / Browser Actuation (uncheck for Safe Dry-Run)
        </label>
      </form>

      {pendingSessionId && (
        <div className="w-full max-w-2xl mb-4 flex items-center justify-between rounded-lg border border-amber-500/40 bg-amber-950/30 p-4">
          <span className="text-sm text-amber-200">
            Session <strong>{pendingSessionId}</strong> paused at human-in-the-loop approval gate.
          </span>
          <button
            onClick={handleApproveAndResume}
            disabled={loading}
            className="rounded-md bg-amber-500 px-4 py-2 text-xs font-bold text-black hover:bg-amber-400"
          >
            Approve &amp; Resume
          </button>
        </div>
      )}

      <div className="w-full max-w-2xl space-y-3">
        {events.map((ev, idx) => (
          <pre
            key={idx}
            className="overflow-x-auto rounded-lg border border-neutral-800 bg-neutral-950 p-4 text-xs text-cyan-300"
          >
            {JSON.stringify(ev, null, 2)}
          </pre>
        ))}
      </div>
    </main>
  );
}
