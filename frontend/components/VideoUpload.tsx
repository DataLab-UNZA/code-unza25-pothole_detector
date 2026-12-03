"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useDropzone } from "react-dropzone";
import { useRouter } from "next/navigation";
import { TOKEN_KEY, api, type Job } from "@/lib/api";

type Phase = "idle" | "uploading" | "processing" | "done" | "error";

export default function VideoUpload() {
  const router = useRouter();
  const [file, setFile] = useState<File | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [uploadPct, setUploadPct] = useState(0);
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [interval, setIntervalN] = useState(30);
  const [maxKeyframes, setMaxKeyframes] = useState(300);
  const [conf, setConf] = useState(0.4);
  const [token, setToken] = useState("");
  useEffect(() => { try { setToken(localStorage.getItem(TOKEN_KEY) ?? ""); } catch { /* ignore */ } }, []);
  const saveToken = (t: string) => { setToken(t); try { localStorage.setItem(TOKEN_KEY, t); } catch { /* ignore */ } };
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  const onDrop = useCallback((accepted: File[]) => {
    if (accepted[0]) { setFile(accepted[0]); setError(null); setPhase("idle"); }
  }, []);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop, multiple: false,
    accept: { "video/mp4": [".mp4"], "video/x-msvideo": [".avi"], "video/quicktime": [".mov"], "video/x-matroska": [".mkv"] },
  });

  useEffect(() => () => { if (timer.current) clearInterval(timer.current); }, []);

  const start = async () => {
    if (!file) return;
    setError(null);
    try {
      setPhase("uploading");
      const form = new FormData();
      form.append("file", file);
      const { data } = await api.post("/api/upload", form, {
        onUploadProgress: (e) => e.total && setUploadPct(Math.round((e.loaded / e.total) * 100)),
      });
      const jobId: string = data.jobId;
      setPhase("processing");
      await api.post("/api/process", { jobId, frameInterval: interval, maxKeyframes, confidence: conf });
      timer.current = setInterval(async () => {
        try {
          const { data: j } = await api.get<Job>(`/api/status/${jobId}`);
          setJob(j);
          if (j.status === "done") {
            if (timer.current) clearInterval(timer.current);
            setPhase("done");
            setTimeout(() => router.push(`/results?job=${jobId}`), 800);
          } else if (j.status === "error") {
            if (timer.current) clearInterval(timer.current);
            setPhase("error");
            setError(j.message);
          }
        } catch { /* transient; keep polling */ }
      }, 1500);
    } catch (e: unknown) {
      setPhase("error");
      const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(detail ?? (e instanceof Error ? e.message + " – is the backend running?" : String(e)));
    }
  };

  const pct = phase === "uploading" ? uploadPct : Math.round((job?.progress ?? 0) * 100);
  const busy = phase === "uploading" || phase === "processing";

  return (
    <div className="space-y-6">
      <div
        {...getRootProps()}
        className={`rounded-xl border-2 border-dashed bg-white p-12 text-center cursor-pointer transition-colors ${
          isDragActive ? "border-rust bg-orange-50" : "border-slate-300 hover:border-rust hover:bg-orange-50/40"}`}
      >
        <input {...getInputProps()} />
        <div className="text-5xl mb-3" aria-hidden>🎞️</div>
        {file ? (
          <div>
            <div className="font-bold">{file.name}</div>
            <div className="text-muted text-sm">{(file.size / 1e6).toFixed(1)} MB · click or drop to change</div>
          </div>
        ) : (
          <div>
            <div className="font-bold">{isDragActive ? "Drop the video here" : "Drag and drop a dashcam video"}</div>
            <div className="text-muted text-sm">or click to choose · MP4, AVI, MOV, MKV</div>
          </div>
        )}
      </div>

      <label className="block text-sm">Staff upload token
        <input type="password" value={token} onChange={(e) => saveToken(e.target.value)} disabled={busy}
          placeholder="Issued to DataLab staff" autoComplete="off"
          className="block w-full rounded-md border border-rule bg-white px-2.5 py-1.5 mt-1" /></label>

      <div className="grid grid-cols-3 gap-4 text-sm">
        <label>Every Nth frame
          <input type="number" min={1} value={interval} onChange={(e) => setIntervalN(+e.target.value)} disabled={busy}
            className="block w-full rounded-md border border-rule bg-white px-2.5 py-1.5 mt-1" /></label>
        <label>Max keyframes
          <input type="number" min={1} value={maxKeyframes} onChange={(e) => setMaxKeyframes(+e.target.value)} disabled={busy}
            className="block w-full rounded-md border border-rule bg-white px-2.5 py-1.5 mt-1" /></label>
        <label>Confidence ≥
          <input type="number" step={0.05} min={0.05} max={0.95} value={conf} onChange={(e) => setConf(+e.target.value)} disabled={busy}
            className="block w-full rounded-md border border-rule bg-white px-2.5 py-1.5 mt-1" /></label>
      </div>

      <button onClick={start} disabled={!file || busy}
        className="rounded-lg bg-rust text-white font-medium px-6 py-3 disabled:opacity-40 hover:bg-orange-700 transition-colors">
        {busy ? "Working…" : "Detect potholes"}
      </button>

      {phase !== "idle" && (
        <div className="rounded-xl border border-rule bg-white p-4 shadow-card">
          <div className="flex justify-between text-sm mb-2">
            <span className="font-bold">
              {phase === "uploading" ? "Uploading video" : phase === "processing" ? "Processing on CPU" : phase === "done" ? "Finished" : "Error"}
            </span>
            <span>{pct}%</span>
          </div>
          <div className="h-2.5 rounded-full bg-parchment overflow-hidden">
            <div className="h-full rounded-full bg-rust transition-all" style={{ width: `${pct}%` }} />
          </div>
          {job?.message && <div className="text-sm text-muted mt-2">{job.message}</div>}
          {error && <div className="text-sm text-rust mt-2">{error}</div>}
        </div>
      )}
    </div>
  );
}
