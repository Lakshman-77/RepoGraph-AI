import type { Answer, Repo } from "./model";
import { repositoryURL } from "./experience";

const backend = "https://repograph-import-l77.insightfuldart1024.chatgpt.site";
let active: Repo | undefined;
let worker: Worker | undefined;
let files: Record<string, string[]> | undefined;
const createWorker = () => new Worker(import.meta.env.BASE_URL + "worker.js");

async function read<T>(file: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(import.meta.env.BASE_URL + file, { signal });
  if (!response.ok) throw Error("Demo files unavailable. Refresh to try again.");
  return response.json();
}

function run<T>(engine: Worker, body: unknown, signal?: AbortSignal, transfer: Transferable[] = []): Promise<T> {
  signal?.throwIfAborted();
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
      reject(Error("The analyzer stopped. Reload the page to reopen the repository."));
    }
    const timeout = setTimeout(fail, 60000);
    signal?.addEventListener("abort", abort, {once: true});
    engine.addEventListener("message", receive);
    engine.addEventListener("error", fail);
    engine.postMessage({id, body}, transfer);
  });
}

async function openPublic(url: string, signal?: AbortSignal) {
  const name = repositoryURL(url).slice("https://github.com/".length);
  const response = await fetch(backend + "/v1/source/" + name, {
    credentials: "omit", referrerPolicy: "no-referrer", signal,
  }).catch(() => { throw Error("The import service is unavailable. Retry or open the sample."); });
  if (!response.ok) {
    const problem = await response.json().catch(() => ({}));
    throw Error(problem.detail || "GitHub could not deliver this repository. Try again shortly.");
  }
  if (!response.headers.get("content-type")?.startsWith("application/zip"))
    throw Error("Could not retrieve the public source archive.");
  const archive = await response.arrayBuffer();
  signal?.throwIfAborted();
  const next = createWorker();
  try {
    const repo = await run<Repo>(next, {name, archive}, signal, [archive]);
    signal?.throwIfAborted();
    worker?.terminate();
    worker = next;
    active = repo;
    return repo;
  } catch (error) {
    next.terminate();
    throw error;
  }
}

export async function analyze(body: unknown, signal?: AbortSignal): Promise<Answer> {
  if (!active || (body as {snapshot:string}).snapshot !== active.snapshot || (!worker && !active.demo))
    throw Error("Reopen the repository to restore its index.");
  return run<Answer>(worker ??= createWorker(), body, signal);
}

export async function request<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  if (path === "workspace") return openPublic((body as {url:string}).url, signal) as Promise<T>;
  if (path === "demo") {
    const demo = await read<Repo>("demo.json", signal);
    signal?.throwIfAborted();
    worker?.terminate();
    worker = undefined;
    active = demo;
    return demo as T;
  }
  if (path === "search") return analyze({...body as object, search: true}, signal) as Promise<T>;
  if (!active) throw Error("Open a repository first.");
  if (path === "overview/" + active.snapshot) return active.inventory as T;
  if (path.startsWith("source/" + active.snapshot + "?")) {
    const file = new URL(path, location.href).searchParams.get("path")!;
    if (!active.demo && worker) return run<T>(worker, {source:file}, signal);
    if (active.demo) {
      files ??= await read<Record<string, string[]>>("sources.json", signal);
      if (Object.hasOwn(files, file)) return {lines: files[file]} as T;
    }
  }
  throw Error("Reopen the repository to refresh the source.");
}
