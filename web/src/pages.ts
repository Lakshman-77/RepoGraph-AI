import type { Answer, Repo } from "./model";

let demo: Repo | undefined;
let files: Record<string, string[]> | undefined;

async function read<T>(file: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(import.meta.env.BASE_URL + file, { signal });
  if (!response.ok) throw Error("Demo files unavailable. Refresh to try again.");
  return response.json();
}

let worker: Worker | undefined;
export async function analyze(body: unknown, signal?: AbortSignal): Promise<Answer> {
  signal?.throwIfAborted();
  const engine = worker ??= new Worker(import.meta.env.BASE_URL + "worker.js");
  const id = crypto.randomUUID();
  return new Promise((resolve, reject) => {
    function cleanup() {
      engine.removeEventListener("message", receive);
      engine.removeEventListener("error", fail);
      signal?.removeEventListener("abort", abort);
      clearTimeout(timeout);
    }
    function receive({data}: MessageEvent) {
      if (data.id !== id) return;
      cleanup();
      if (data.error) reject(Error(data.error));
      else resolve(data.result);
    }
    function abort() {
      cleanup();
      reject(signal?.reason);
    }
    function fail() {
      cleanup();
      engine.terminate();
      if (worker === engine) worker = undefined;
      reject(Error("Could not start the browser analyzer. Check your connection and retry."));
    }
    const timeout = setTimeout(fail, 60000);
    signal?.addEventListener("abort", abort, {once: true});
    engine.addEventListener("message", receive);
    engine.addEventListener("error", fail);
    engine.postMessage({id, body});
  });
}

export async function request<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  demo ??= await read<Repo>("demo.json", signal);
  if (path === "demo") return demo as T;
  if (path.startsWith("overview/")) return demo.inventory as T;
  if (path.startsWith("source/")) {
    files ??= await read<Record<string, string[]>>("sources.json", signal);
    const file = new URL(path, location.href).searchParams.get("path")!;
    if (Object.hasOwn(files, file)) return {lines: files[file]} as T;
  }
  if (path === "search") return analyze({...body as object, search: true}, signal) as Promise<T>;
  throw Error("This demo uses one pinned repository. Run RepoGraph locally to import another.");
}
