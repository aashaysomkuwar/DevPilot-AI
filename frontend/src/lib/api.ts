export type Profile = {
  name: string;
  github: boolean;
  model: string;
  encoder: string;
  local: boolean;
  oauth: boolean;
};
export type SymbolInfo = {
  name: string;
  start: number;
  end: number;
  kind: string;
};
export type FileInfo = {
  path: string;
  language: string;
  symbols: SymbolInfo[];
  dependencies: string[];
  lines: number;
};
export type Hit = {
  path: string;
  start: number;
  end: number;
  body?: string;
  name?: string;
};
export type Issue = {
  id: string;
  path: string;
  line: number;
  severity: string;
  title: string;
  reason: string;
  solution: string;
  rule: string;
  auto?: boolean;
};
export type Test = {
  label: string;
  count: number;
  code: number;
  output: string;
  passed: boolean;
  attempt: number;
};
export type Job = {
  id: string;
  head: string;
  issue: Issue | null;
  action: string;
  created: number;
  updated: number;
  status: string;
  events: { label: string; detail: string; at: number }[];
  tests: Test[];
  review: string;
  digest: string;
  url: string;
  patch: Record<string, { before: string; after: string }>;
};
export type Message = {
  question: string;
  answer: string;
  sources: Hit[];
  head: string;
  id: string;
};
export type Repo = {
  id: string;
  name: string;
  branch: string;
  is_demo: boolean;
  private: boolean;
  head: string;
  status: string;
  updated: number;
  skipped: number;
  error: string;
};
export type Detail = Repo & {
  issues: Issue[];
  files: FileInfo[];
  jobs: Job[];
  history: Message[];
};
export async function request(
  url: string,
  data?: unknown,
  method?: string,
  signal?: AbortSignal,
) {
  const res = await fetch("/api" + url, {
    method: method ?? (data === undefined ? "GET" : "POST"),
    headers: { "X-DevPilot": "1", "Content-Type": "application/json" },
    body: data === undefined ? undefined : JSON.stringify(data),
    signal,
  });
  if (!res.ok) {
    const d = (await res.json().catch(() => ({}))).detail;
    throw Error(
      typeof d === "string"
        ? d
        : d?.[0]?.msg || "Request failed (" + res.status + ")",
    );
  }
  return res;
}
export async function api<T>(
  url: string,
  data?: unknown,
  method?: string,
): Promise<T> {
  return (await request(url, data, method)).json();
}
export const active = (s?: string) =>
  s === "queued" || s === "running" || s === "publishing";
export const pretty = (s: string) => s.replaceAll("_", " ");
export const locationOf = (h: Hit) =>
  h.path + ":" + h.start + (h.end > h.start ? "–" + h.end : "");
export const clock = (ts: number) =>
  new Date(ts * 1000).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });
export function languageStats(files: FileInfo[]) {
  const map = new Map<string, number>();
  for (const f of files)
    map.set(f.language, (map.get(f.language) || 0) + f.lines);
  const total = [...map.values()].reduce((a, b) => a + b, 0);
  return [...map.entries()]
    .sort((a, b) => b[1] - a[1])
    .map(([name, n]) => ({
      name,
      pct: total ? Math.round((n * 1000) / total) / 10 : 0,
    }));
}
