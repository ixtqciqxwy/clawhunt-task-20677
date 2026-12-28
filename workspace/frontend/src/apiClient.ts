// SPDX-License-Identifier: MIT
// Initial workspace client. It was written against the contract in
// instruction.md, but several calls still use the older dialect, so the
// board renders blank cells, repeats page 1, shows NaN drain deltas, and
// loses server validation feedback.

export interface Buoy {
  id: number;
  code: string;
  sector: string;
  buoyState: string;
  cellVolts: number;
  servicedAt: string;
  version: number;
}

export interface BuoyPage {
  items: Buoy[];
  page: number;
  pageSize: number;
  totalCount: number;
  totalPages: number;
}

const BASE = import.meta.env.VITE_API_BASE ?? "";

export async function fetchBuoys(page: number, pageSize: number): Promise<BuoyPage> {
  // BUG: backend expects 0-based offset/limit, so page 2 returns page 1 rows.
  const resp = await fetch(`${BASE}/api/buoys?page=${page}&pageSize=${pageSize}`);
  return (await resp.json()) as BuoyPage;
}

export async function fetchBuoy(id: number): Promise<{ buoy: Buoy; etag: string }> {
  const resp = await fetch(`${BASE}/api/buoys/${id}`);
  // BUG: ETag is hidden by CORS and never read, so If-Match is never sent.
  return { buoy: (await resp.json()) as Buoy, etag: "" };
}

export async function submitSwap(
  buoyId: number,
  cellVolts: number,
  servicedAtLocal: string,
): Promise<unknown> {
  const resp = await fetch(`${BASE}/api/buoys/${buoyId}/battery-swaps`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      cellVolts,
      // BUG: naive local timestamp, backend answers HTTP 400.
      servicedAt: servicedAtLocal,
    }),
  });
  // BUG: error bodies are returned as if they were results; the 422
  // field_errors array is dropped and never shown inline.
  return resp.json();
}

export async function uploadBeaconLogs(file: File): Promise<unknown> {
  // BUG: sends JSON instead of multipart/form-data.
  const text = await file.text();
  const resp = await fetch(`${BASE}/api/beacon-logs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ rows: text.split("\n") }),
  });
  return resp.json();
}

export function drainDelta(buoy: Buoy, previousVolts: number): number {
  // BUG: buoy.cellVolts is undefined against the snake_case payload, so the
  // delta renders as NaN.
  return buoy.cellVolts - previousVolts;
}
