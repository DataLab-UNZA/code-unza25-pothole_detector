import { api } from "@/lib/api";

export type Mp = { constituency_2026: string; mp: string; party: string; source_url: string };
export type Cllr = { council: string; councillor: string; head_title: string; head: string; source_url: string; collected: string };
export type Reps = { source: string; collected: string; constituencies: Record<string, Mp>; unmatched: Record<string, string>; wards?: Record<string, Cllr> };

let cache: Promise<Reps> | null = null;
/** 2026 MPs and ward councillors (GET /api/representatives), loaded once and shared. */
export function loadReps(): Promise<Reps> {
  cache ??= api.get<Reps>("/api/representatives").then((r) => r.data);
  return cache.catch((e) => { cache = null; throw e; });
}
