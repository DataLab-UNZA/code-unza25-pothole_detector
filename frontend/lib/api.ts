import axios, { type AxiosInstance } from "axios";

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
  gpsImage?: string | null; // the GPS text cut out of the original frame
  originalImage?: string | null; // the whole original frame, with plates, faces and heads blurred
  gpsInterpolated?: boolean; // position estimated between two readable GPS fixes
  seen?: number | null; // keyframes in which this pothole was seen (batch runs merge repeats)
  clip?: string | null;
  drivenAgain?: string | null; // last day of the newest later trip on this road; null = this is the latest survey
  recordedBy?: Contributor; // who filmed the footage (credited in the popup)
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

/** Detections left off the maps and out of the counts, because they show no road damage (backend hidden_rules):
 *  job id -> [low, medium, high certainty]. They stay in the two downloads, with the rule. */
export type Hidden = Record<string, [number, number, number]>;
export const hiddenTotal = (h?: Hidden) => Object.values(h ?? {}).flat().reduce((a, b) => a + b, 0);

export interface Results {
  hidden?: Hidden;
  job: Job;
  detections: PotholeDetection[];
  tracks: [number, number][][]; // one [lon, lat] line per clip
  mapUrl: string;
  geojsonUrl: string;
}

/** GET /api/stats: counts per run and area; counts rows are [job index, area index, low, medium, high]. */
export interface StatsSummary {
  hidden?: Hidden;
  jobs: Job[];
  areas: (string | null)[][]; // [province, district, constituency, ward]
  counts: [number, number, number, number, number][];
}

export interface AllResults {
  hidden?: Hidden;
  jobs: Job[];
  detections: PotholeDetection[];
  tracks: Record<string, [number, number][][]>; // job id -> lines of [lon, lat]
}

/** GET /api/surveys (backend/services/surveys.py): repeat surveys, worked out when a run is published. */
export type Verdict = "fewer" | "similar" | "more" | "few" | "dark"; // dark: mostly filmed after sunset, not judged
export interface Stretch {
  line: [number, number][]; m: number; // [lon, lat] and length in metres
  a: string[]; b: string[]; // ids of the detections in the earlier and later period
  adjA: number; adjB: number; // counts adjusted to the lower keyframe rate of the two periods; the verdict uses these
  verdict: Verdict;
  out: [number, number]; // detections left out because the box is almost never a pothole
  dateA: [string, string] | null; dateB: [string, string] | null; // first and last day of the newest trip there
  area: { province: string | null; district: string | null; constituency: string | null; ward: string | null } | null;
}
export interface Surveys {
  rule: { radiusM: number; stretchM: number; minTotal: number; minZ: number; sameIou: number; sameMin: number; bigBox: number; roadTop: number };
  runs: { id: string; start: string; end: string }[];
  superseded: Record<string, number>; // detection id -> index in runs of the newest later trip on that road
  totals: { all: [number, number, number]; latest: [number, number, number] }; // low, medium, high certainty
  latestAreas: [string | null, string | null, string | null, string | null, number, number, number][]; // area, then low, medium, high
  periods: string[];
  pairs: Record<string, Stretch[]>; // "2023-2026"
}

export const PUBLIC_MODE = process.env.NEXT_PUBLIC_PUBLIC_MODE === "1";
// Offline copy (GitHub Pages): the same app reads files written by backend/export_static.py instead of the API.
export const STATIC_MODE = process.env.NEXT_PUBLIC_STATIC === "1";
export const BASE_PATH = process.env.NEXT_PUBLIC_BASE_PATH || "";
export const LIVE_URL = "https://datalab.unza.zm/apps/road-condition/";
export const TOKEN_KEY = "pothole-upload-token";
/** People who share dashcam footage, keyed by the recorded_by value in a run's stats (batch_process.py --recorded-by).
 *  Add a contributor here with their title and links (website, LinkedIn, Facebook ...). */
export type Contributor = { name: string; url?: string; links?: { label: string; url: string }[] };
export const CONTRIBUTORS: Record<string, Contributor> = {
  "Lighton Phiri": { name: "Dr. Lighton Phiri", url: "https://lightonphiri.org" },
};
/** Credited when a run's stats carry no recorded_by (all runs so far were filmed by him). */
export const DEFAULT_RECORDER = "Lighton Phiri";
export const recorderOf = (j?: Job): Contributor => {
  const k = String(j?.stats?.recorded_by ?? DEFAULT_RECORDER);
  return CONTRIBUTORS[k] ?? { name: k };
};

const live = axios.create({ baseURL: API });
live.interceptors.request.use((cfg) => {
  try {
    const t = localStorage.getItem(TOKEN_KEY);
    if (t) cfg.headers.set("X-Upload-Token", t);
  } catch { /* storage unavailable */ }
  return cfg;
});
const staticFile = (url: string) => {
  if (url === "/api/jobs") return "/data/jobs.json";
  if (url === "/api/results-all") return "/data/results-all.json";
  if (url === "/api/surveys") return "/data/surveys.json";
  if (url === "/api/stats") return "/data/stats.json";
  if (url === "/api/detections.csv") return "/data/detections.csv";
  if (url === "/api/representatives") return "/data/representatives.json";
  const m = url.match(/^\/api\/results\/([\w.-]+)$/);
  return m ? `/data/results/${m[1]}.json` : null;
};
const offline = {
  get: (url: string) => {
    const f = staticFile(url);
    return f ? axios.get(`${BASE_PATH}${f}`) : Promise.reject(new Error("Not available in the offline copy"));
  },
  post: () => Promise.reject(new Error("Not available in the offline copy")),
} as unknown as AxiosInstance;
export const api: AxiosInstance = STATIC_MODE ? offline : live;
/** Every detection as CSV, also the hidden ones, with the rule that hides them. */
export const detectionsCsvUrl = STATIC_MODE ? `${BASE_PATH}/data/detections.csv` : `${API}/api/detections.csv`;
export const assetUrl = (p: string) => p.startsWith("https://") ? p : `${STATIC_MODE ? BASE_PATH : API}${p}`;
export const mapsLink = (lat: number, lng: number) => `https://www.google.com/maps/search/?api=1&query=${lat.toFixed(6)},${lng.toFixed(6)}`;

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
export const ACCENT = "#3B3FB0"; // DataLab indigo
export const confLabel = (c: number) => (c >= 0.7 ? "High" : c >= 0.5 ? "Medium" : "Low");
export const timeOf = (ts: string) => (ts.includes("T") ? ts.split("T")[1] : ts);
export const dateOf = (ts: string) => (ts.includes("T") ? ts.split("T")[0] : "");
