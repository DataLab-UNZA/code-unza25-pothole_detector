import type { Stretch, Verdict } from "@/lib/api";
import type { Area } from "@/components/AreaFilter";
import { mapsLink } from "@/lib/api";

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
/** "2026-08-04" or "2026-08-04T10:00:00" -> "August 4, 2026" */
export const longDate = (iso: string) => {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return m ? `${MONTHS[m - 1]} ${d}, ${y}` : iso;
};
export const dateRange = (r: [string, string] | null) => (!r ? "date not known" : r[0] === r[1] ? longDate(r[0]) : `${longDate(r[0])} to ${longDate(r[1])}`);

/** Blue and orange stay apart for colour-blind readers; neither says "good" or "bad" as green and red would. */
export const VERDICTS: Record<Verdict, { label: string; colour: string; weight: number }> = {
  fewer: { label: "Fewer detected", colour: "#1d4ed8", weight: 8 },
  more: { label: "More detected", colour: "#c2410c", weight: 8 },
  similar: { label: "Similar", colour: "#475569", weight: 5 },
  few: { label: "Too few to judge", colour: "#94a3b8", weight: 4 },
  dark: { label: "Filmed in the dark, not judged", colour: "#854d0e", weight: 4 },
};
export const PERIOD_COLOURS = { a: "#7c3aed", b: "#0f766e" } as const; // earlier, later

export const inStretchArea = (s: Stretch, a: Area) =>
  (["province", "district", "constituency", "ward"] as const).every((k) => !a[k] || s.area?.[k] === a[k]);
export const midOf = (s: Stretch): [number, number] => { const [lon, lat] = s.line[Math.floor(s.line.length / 2)]; return [lat, lon]; };
/** Largest differences first. */
export const flagged = (st: Stretch[]) => st.filter((s) => s.verdict === "fewer" || s.verdict === "more")
  .sort((x, y) => Math.abs(y.adjA - y.adjB) - Math.abs(x.adjA - x.adjB));
/** Totals adjusted to the same frame rate (see backend/services/surveys.py), as [earlier, later]. */
export const adjusted = (st: Stretch[]): [number, number] => [Math.round(st.reduce((n, s) => n + s.adjA, 0)), Math.round(st.reduce((n, s) => n + s.adjB, 0))];
/** Detections left out because the box is almost never a pothole (HOWTO §36). */
export const leftOut = (st: Stretch[]) => st.reduce((n, s) => n + (s.out?.[0] ?? 0) + (s.out?.[1] ?? 0), 0);
export const kmOf = (st: Stretch[]) => st.reduce((n, s) => n + s.m, 0) / 1000;

export function saveCsv(name: string, rows: (string | number)[][]) {
  const text = rows.map((l) => l.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(",")).join("\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
  a.download = name; a.click();
}

export function stretchCsv(st: Stretch[], from: string, to: string) {
  const rows = [...flagged(st), ...st.filter((s) => s.verdict === "similar"), ...st.filter((s) => s.verdict === "dark"), ...st.filter((s) => s.verdict === "few")].map((s) => {
    const [lat, lon] = midOf(s);
    return [VERDICTS[s.verdict].label, s.a.length, s.b.length, s.adjA, s.adjB, ...(s.out ?? [0, 0]), s.m, dateRange(s.dateA), dateRange(s.dateB),
      s.area?.province ?? "", s.area?.district ?? "", s.area?.constituency ?? "", s.area?.ward ?? "", lat, lon, mapsLink(lat, lon)];
  });
  saveCsv(`road-condition-monitor-comparison-${from}-${to}.csv`, [["Change", `Detections ${from}`, `Detections ${to}`,
    `Adjusted ${from}`, `Adjusted ${to}`, `Left out ${from}`, `Left out ${to}`, "Length (m)",
    `Last driven in ${from}`, `Last driven in ${to}`, "Province", "District", "Constituency", "Ward", "Latitude (middle)", "Longitude (middle)", "Google Maps"], ...rows]);
}
