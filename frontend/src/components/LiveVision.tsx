import { useEffect, useRef, useState } from "react";
import type { RiskAssessment } from "../types";

const MODES = ["Visible", "Number plate", "Smoke", "Body condition", "Wheel", "Thermal", "Engine noise", "Driver + helper"];

type Result = { vehicles: { type: string }[]; plates: { text: string; review: boolean }[]; smoke: Record<string, number> | null; smoke_model: boolean; people: number | null };

function describe(mode: string, r: Result) {
  if (mode === "Number plate") return r.plates.map((p) => `${p.text}${p.review ? " (officer check)" : ""}`).join(", ") || "No plate found";
  if (mode === "Driver + helper") {
    if (r.people === null) return "No truck found: not checked";
    if (r.people >= 2) return `${r.people} people seen: officer to confirm helper`;
    return `${r.people} seen: officer check`;
  }
  if (mode === "Smoke") {
    if (!r.smoke_model) return "Smoke model not trained: not checked";
    if (!r.smoke) return "No vehicle found: not checked";
    return Object.entries(r.smoke).map(([k, v]) => `${k} ${Math.round(v * 100)}%`).join(" | ");
  }
  return r.vehicles.map((v) => v.type).join(", ") || "No vehicle found";
}

function Tile({ token, index, cams, camId, onCam, latest, active, onSelect }: {
  token: string; index: number; cams: MediaDeviceInfo[]; camId: string; onCam: (id: string) => void;
  latest?: RiskAssessment; active: boolean; onSelect: () => void;
}) {
  const video = useRef<HTMLVideoElement>(null);
  const [mode, setMode] = useState(MODES[index]);
  const [level, setLevel] = useState(0);
  const [fault, setFault] = useState("");
  const [file, setFile] = useState("");
  const [result, setResult] = useState("");
  const [on, setOn] = useState(false);
  const canAnalyse = ["Visible", "Number plate", "Smoke", "Driver + helper"].includes(mode);
  const showVideo = mode !== "Thermal" && mode !== "Engine noise";

  useEffect(() => {
    setFault("");
    if (file || !camId || !showVideo) return;
    let stream: MediaStream | undefined;
    let stopped = false;
    navigator.mediaDevices.getUserMedia({ video: { deviceId: { exact: camId } } })
      .then((s) => {
        if (stopped) { s.getTracks().forEach((x) => x.stop()); return; }
        stream = s;
        if (video.current) video.current.srcObject = s;
      })
      .catch(() => setFault("Camera could not be opened"));
    return () => { stopped = true; stream?.getTracks().forEach((x) => x.stop()); };
  }, [camId, showVideo, file]);

  useEffect(() => () => { if (file) URL.revokeObjectURL(file); }, [file]);

  useEffect(() => {
    setResult("");
    if (!on || !canAnalyse || (!camId && !file)) return;
    let stopped = false, timer = 0;
    const step = async () => {
      const v = video.current;
      if (v && v.videoWidth && !(file && (v.paused || v.ended))) {
        const canvas = document.createElement("canvas");
        canvas.width = Math.min(1280, v.videoWidth);
        canvas.height = Math.round((canvas.width * v.videoHeight) / v.videoWidth);
        canvas.getContext("2d")?.drawImage(v, 0, 0, canvas.width, canvas.height);
        const blob = await new Promise<Blob | null>((done) => canvas.toBlob(done, "image/jpeg", 0.85));
        try {
          const res = await fetch("/api/v1/analyze/frame", { method: "POST", body: blob, headers: { Authorization: `Bearer ${token}`, "Content-Type": "image/jpeg" } });
          const body = await res.json();
          if (!stopped) setResult(res.ok ? describe(mode, body as Result) : `Analysis failed: ${body.detail}`);
        } catch {
          if (!stopped) setResult("Analysis failed: backend not reachable");
        }
      }
      if (!stopped) timer = window.setTimeout(step, 1500);
    };
    void step();
    return () => { stopped = true; clearTimeout(timer); };
  }, [on, canAnalyse, mode, camId, file, token]);

  useEffect(() => {
    if (mode !== "Engine noise") return;
    let stream: MediaStream | undefined, ctx: AudioContext | undefined, timer = 0, stopped = false;
    navigator.mediaDevices.getUserMedia({ audio: true }).then((s) => {
      if (stopped) { s.getTracks().forEach((x) => x.stop()); return; }
      stream = s;
      ctx = new AudioContext();
      const node = ctx.createAnalyser();
      ctx.createMediaStreamSource(s).connect(node);
      const data = new Uint8Array(node.fftSize);
      timer = window.setInterval(() => {
        node.getByteTimeDomainData(data);
        const rms = Math.sqrt(data.reduce((a, v) => a + (v - 128) ** 2, 0) / data.length);
        setLevel(Math.min(100, Math.round(rms * 2)));
      }, 150);
    }).catch(() => setFault("Microphone could not be opened"));
    return () => { stopped = true; clearInterval(timer); stream?.getTracks().forEach((x) => x.stop()); void ctx?.close(); };
  }, [mode]);

  const smoke = latest?.smoke_rating;
  const note: Record<string, string> = {
    "Visible": "Live picture only",
    "Number plate": `Last record: ${latest?.plate_display || "none"}`,
    "Smoke": `Last record: ${smoke && smoke.rating !== null ? "smoke detected" : "not checked"}. Tick Analyse for this picture.`,
    "Driver + helper": "Tick Analyse. A camera cannot always see inside the cabin.",
    "Body condition": "Detector not connected: not checked",
    "Wheel": "Detector not connected: not checked",
    "Thermal": "No radiometric camera connected",
    "Engine noise": "Microphone level only. No fault detection.",
  };

  return (
    <div className={`cam-tile ${active ? "active" : ""}`} onClick={onSelect}>
      <div className="cam-bar">
        <strong>View {index + 1}</strong>
        <select aria-label="Mode" value={mode} onChange={(e) => setMode(e.target.value)}>
          {MODES.map((m) => <option key={m}>{m}</option>)}
        </select>
        <select aria-label="Camera" value={camId} onChange={(e) => onCam(e.target.value)}>
          <option value="">No camera</option>
          {cams.map((c, i) => <option key={c.deviceId} value={c.deviceId}>{c.label || `Camera ${i + 1}`}</option>)}
        </select>
        <label className="btn">Upload video
          <input type="file" accept="video/*" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) setFile(URL.createObjectURL(f)); e.target.value = ""; }} />
        </label>
        {file && <button type="button" className="btn" onClick={() => setFile("")}>Use camera</button>}
        <label><input type="checkbox" checked={on} disabled={!canAnalyse} onChange={(e) => setOn(e.target.checked)} /> Analyse</label>
      </div>
      <div className="cam-screen">
        {fault ? <span>{fault}</span>
          : mode === "Engine noise" ? <meter min={0} max={100} value={level} aria-label="Sound level" />
          : mode === "Thermal" ? <span>Not connected</span>
          : file ? <video key="file" ref={video} src={file} autoPlay muted controls playsInline />
          : camId ? <video key="cam" ref={video} autoPlay muted playsInline />
          : <span>Choose a camera</span>}
      </div>
      <div className="cam-note">{on && canAnalyse ? result || "Waiting for picture..." : note[mode]}</div>
    </div>
  );
}

export function LiveVision({ token, latest }: { token: string; latest?: RiskAssessment }) {
  const [cams, setCams] = useState<MediaDeviceInfo[]>([]);
  const [chosen, setChosen] = useState(["", "", "", ""]);
  const [active, setActive] = useState(0);

  const detect = async () => {
    try {
      const s = await navigator.mediaDevices.getUserMedia({ video: true });
      const list = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === "videoinput");
      s.getTracks().forEach((x) => x.stop());
      setCams(list);
    } catch { setCams([]); }
  };
  useEffect(() => { void detect(); }, []);
  const assign = (i: number, id: string) => setChosen((c) => c.map((v, n) => (n === i ? id : v)));

  return (
    <div className="live-layout">
      <div className="cam-grid">
        {chosen.map((id, i) => (
          <Tile key={i} token={token} index={i} cams={cams} camId={id} onCam={(v) => assign(i, v)}
            latest={latest} active={active === i} onSelect={() => setActive(i)} />
        ))}
      </div>
      <aside className="card">
        <h2 className="card-title">Cameras</h2>
        <p className="cam-note">Click a view, then a camera.</p>
        {cams.map((c, i) => (
          <button key={c.deviceId} type="button" className="btn cam-item" onClick={() => assign(active, c.deviceId)}>
            {c.label || `Camera ${i + 1}`}
          </button>
        ))}
        {cams.length === 0 && <p>No camera found. Allow camera access.</p>}
        <button type="button" className="btn cam-item" onClick={() => void detect()}>Rescan</button>
      </aside>
    </div>
  );
}
