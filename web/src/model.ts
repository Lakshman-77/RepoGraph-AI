export const hosted = import.meta.env?.MODE === "pages";
export type Inventory = {
  files: string[];
  types: Record<string, number>;
  tests: number;
  readme?: { text: string; url: string };
};
export type Fn = {
  kind?: "function" | "class" | "method";
  owner?: string;
  bases?: string[];
  end?: number;
  name: string;
  file: string;
  line: number;
  code?: string[];
};
export type Edge = { caller: string; callee: string; line: number };
export type Repo = {
  demo?: boolean;
  repository: string;
  assistant_files?: number;
  inventory?: Inventory;
  graph?: {
    symbols: Fn[];
    calls: Edge[];
    routes?: {
      file: string;
      line: number;
      method: string;
      path: string;
      framework: string;
      handler: string;
    }[];
    framework?: {
      source: string;
      target: string;
      label: string;
      file: string;
      line: number;
      route?: number;
    }[];
    requests?: {
      source: string;
      file: string;
      line: number;
      method: string;
      path: string;
      matches: number;
    }[];
  };
  commit: string;
  snapshot: string;
  stats: {
    indexed_files: number;
    web_files?: number;
    classes: number;
    functions: number;
    call_sites: number;
  };
  functions: Fn[];
  calls: Edge[];
  warnings: string[];
};
export type Hit = {
  location?: string;
  name: string;
  file: string;
  first_line: number;
  last_line?: number;
  snippet: string;
  url: string;
  path?: Array<Edge & { url: string }>;
  score: number | null;
};
export type Answer = {
  query: string;
  strategy: string;
  selection?: string;
  target?: string;
  graph_target?: string;
  tools: string[];
  answer: string;
  choices?: string[];
  results: Hit[];
  citations?: string[];
  generated_summary?: { text: string; sources: string[] };
};
export const short = (name: string) => name.split(".").at(-1)!;
export const link = (r: Repo, f: Fn, line = f.line) =>
  "https://github.com/" +
  r.repository +
  "/blob/" +
  r.commit +
  "/" +
  f.file.split("/").map(encodeURIComponent).join("/") +
  "#L" +
  line;
export async function api<T>(
  path: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  if (hosted) return (await import("./pages")).request<T>(path, body, signal);
  const res = await fetch(
    "/" + path,
    body
      ? {
          signal,
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : { signal },
  );
  const data = await res
    .json()
    .catch(() => ({ detail: "Could not reach the API." }));
  if (!res.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "Check the repository URL or query.",
    );
  return data;
}
export function impact(r: Repo, target: string) {
  const roots = [
    target,
    ...r.functions.filter((fn) => fn.owner === target).map((fn) => fn.name),
  ];
  const paths = new Map<string, Edge[]>(roots.map((name) => [name, []])),
    queue = [...roots];
  const incoming = new Map<string, Edge[]>();
  for (const e of r.calls) {
    if (!incoming.has(e.callee)) incoming.set(e.callee, []);
    incoming.get(e.callee)!.push(e);
  }
  for (const name of queue)
    for (const e of incoming.get(name) ?? []) {
      if (!paths.has(e.caller)) {
        paths.set(e.caller, [e, ...paths.get(name)!]);
        queue.push(e.caller);
      }
    }
  for (const root of roots) paths.delete(root);
  return [...paths.values()];
}

// First record is the retrieved evidence. The final record contains validated citations.
export async function chat(
  body: unknown,
  preview: (hits: Hit[]) => void,
  signal?: AbortSignal,
): Promise<Answer> {
  if (hosted) return (await import("./pages")).analyze(body, signal);
  const response = await fetch("/chat?stream=true", {
    signal,
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok || !response.body)
    throw Error((await response.json()).detail || "Chat unavailable");
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  const cancel = () => {
    void reader.cancel().catch(() => {});
  };
  signal?.addEventListener("abort", cancel, { once: true });
  try {
    signal?.throwIfAborted();
    let pending = "";
    for (;;) {
      const { done, value } = await reader.read();
      signal?.throwIfAborted();
      if (done) throw Error("Answer interrupted. Please retry.");
      pending += value;
      const records = pending.split("\n");
      pending = records.pop()!;
      for (const line of records) {
        const record = JSON.parse(line);
        if (record.preview) preview(record.preview);
        else return record;
      }
    }
  } finally {
    signal?.removeEventListener("abort", cancel);
    reader.releaseLock();
  }
}
