import axios from "axios";

export const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface PotholeDetection {
  id: string;
  latitude: number;
  longitude: number;
  confidence: number;
  timestamp: string;
  cropImage?: string; // close-up of the pothole (public)
  frameImage: string; // URL path served by the backend, e.g. /data/<job>/frames/frame_000030.jpg
  frameIndex?: number;
  speedKmh?: number | null;
  jobId?: string;
  jobTitle?: string; // survey run name (all-runs view)
  province?: string | null; district?: string | null; // 2016–2021 electoral boundaries
  constituency?: string | null; ward?: string | null;
  gpsInterpolated?: boolean; // position estimated between two readable GPS fixes
  seen?: number | null; // keyframes in which this pothole was seen (batch runs merge repeats)
  clip?: string | null;
}

export interface Job {
  id: string;
  filename: string;
  created_at: string;
  status: "uploaded" | "queued" | "processing" | "done" | "error";
  progress: number;
  message: string;
  stats?: Record<string, number | string> | null;
}

export interface Results {
  job: Job;
  detections: PotholeDetection[];
  tracks: [number, number][][]; // one [lon, lat] line per clip
  mapUrl: string;
  geojsonUrl: string;
}

export interface AllResults {
  jobs: Job[];
  detections: PotholeDetection[];
  tracks: Record<string, [number, number][][]>; // job id -> lines of [lon, lat]
}

export const PUBLIC_MODE = process.env.NEXT_PUBLIC_PUBLIC_MODE === "1";
export const TOKEN_KEY = "pothole-upload-token";

export const api = axios.create({ baseURL: API });
api.interceptors.request.use((cfg) => {
  try {
    const t = localStorage.getItem(TOKEN_KEY);
    if (t) cfg.headers.set("X-Upload-Token", t);
  } catch { /* storage unavailable */ }
  return cfg;
});
export const assetUrl = (p: string) => `${API}${p}`;

// Provincial capitals; zoom levels as in the original application
export const PROVINCES: Record<string, { lat: number; lng: number; zoom: number; capital: string }> = {
  Lusaka: { lat: -15.4167, lng: 28.2833, zoom: 12, capital: "Lusaka" },
  Copperbelt: { lat: -12.9587, lng: 28.6366, zoom: 11, capital: "Ndola" },
  Central: { lat: -14.4469, lng: 28.4464, zoom: 10, capital: "Kabwe" },
  Southern: { lat: -16.8065, lng: 26.9875, zoom: 10, capital: "Choma" },
  Luapula: { lat: -11.1999, lng: 28.8943, zoom: 10, capital: "Mansa" },
  Eastern: { lat: -13.6333, lng: 32.65, zoom: 9, capital: "Chipata" },
  Northern: { lat: -10.2129, lng: 31.1808, zoom: 9, capital: "Kasama" },
  Muchinga: { lat: -10.5414, lng: 32.0816, zoom: 9, capital: "Chinsali" },
  "North-Western": { lat: -12.1688, lng: 26.3894, zoom: 9, capital: "Solwezi" },
  Western: { lat: -15.2484, lng: 23.1274, zoom: 9, capital: "Mongu" },
};

/** Marker / badge colour by detection confidence */
export const confColour = (c: number) => (c >= 0.7 ? "#dc2626" : c >= 0.5 ? "#f97316" : "#eab308");
export const confLabel = (c: number) => (c >= 0.7 ? "High" : c >= 0.5 ? "Medium" : "Low");
export const timeOf = (ts: string) => (ts.includes("T") ? ts.split("T")[1] : ts);
export const dateOf = (ts: string) => (ts.includes("T") ? ts.split("T")[0] : "");
