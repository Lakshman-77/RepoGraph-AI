import { hosted } from "./model";
import { Quality } from "./Quality";
import { answerText, errorMessage, restore, remember } from "./experience";
import { useEffect, useState, useMemo, useRef } from "react";
import {
  Copy,
  Download,
  Check,
  BookOpen,
  Pencil,
  GitFork,
  Workflow,
  FlaskConical,
  Trash2,
  Square,
  ArrowUpRight,
  ArrowUp,
  ArrowRight,
  ChevronRight,
  ExternalLink,
  Search,
  LoaderCircle,
  Sparkles,
  FileCode2,
} from "lucide-react";
import Prism from "prismjs";
import "prismjs/components/prism-python";
import "prismjs/components/prism-typescript";
import bench from "../../evaluation/benchmark-results.json";
import {
  api,
  chat,
  impact,
  short,
  link,
  type Fn,
  type Repo,
  type Hit,
  type Answer,
} from "./model";

function Code({
  text,
  line,
  file,
}: {
  text: string;
  line: number;
  file: string;
}) {
  const language = file.endsWith(".py")
    ? "python"
    : /\.[cm]?tsx?$/.test(file)
      ? "typescript"
      : /\.[cm]?jsx?$/.test(file)
        ? "javascript"
        : "";
  return (
    <pre>
      {text.split("\n").map((s, i) => (
        <div key={i}>
          <span className="ln">{line + i}</span>
          {language ? (
            <code
              dangerouslySetInnerHTML={{
                __html: Prism.highlight(s, Prism.languages[language], language),
              }}
            />
          ) : (
            <code>{s}</code>
          )}
        </div>
      ))}
    </pre>
  );
}
export function Inspector({
  repo,
  f,
  trace,
  inspect,
  explain,
}: {
  repo: Repo;
  f: Fn;
  trace: () => void;
  inspect: (name: string) => void;
  explain: () => void;
}) {
  const [snippet, set] = useState(f.code?.join("\n") || ""),
    [error, fail] = useState("");
  useEffect(() => {
    if (f.code) return;
    let current = true;
    api<Answer>("route", {
      snapshot: repo.snapshot,
      query: f.name,
      target: f.name,
    })
      .then((d) => {
        if (current) set(d.results[0].snippet);
      })
      .catch((e) => {
        if (current) fail(e.message);
      });
    return () => {
      current = false;
    };
  }, [repo, f]);
  const count = (key: "caller" | "callee") =>
    new Set(
      repo.calls
        .filter((e) => e[key] === f.name)
        .map((e) => (key === "caller" ? e.callee : e.caller)),
    ).size;
  return (
    <section className="panel inspect">
      <div className="row between">
        <h3>Source preview</h3>
        <a href={link(repo, f)} target="_blank" title="Open on GitHub">
          <ExternalLink />
        </a>
      </div>
      <small className="kind">{f.kind ?? "function"}</small>
      {f.owner && (
        <button className="plain owner" onClick={() => inspect(f.owner!)}>
          ↖ {f.owner}
        </button>
      )}
      <h2>
        {short(f.name)}
        {f.kind !== "class" && <b>()</b>}
      </h2>
      <small className="mono">
        {f.file} · L{f.line}
      </small>
      {snippet ? (
        <Code text={snippet} line={f.line} file={f.file} />
      ) : (
        <p>{error || "Loading source…"}</p>
      )}
      {f.kind === "class" && (
        <div className="member-list">
          {repo.functions
            .filter((n) => n.owner === f.name)
            .map((m) => (
              <button key={m.name} onClick={() => inspect(m.name)}>
                {short(m.name)}
                <small>L{m.line}</small>
              </button>
            ))}
        </div>
      )}
      <div className="pair">
        <span>
          <b>{count("callee")}</b> callers
        </span>
        <span>
          <b>{count("caller")}</b> callees
        </span>
      </div>
      <button className="wide explain" onClick={explain}>
        <Sparkles /> Explain {f.kind ?? "function"}
      </button>
      <button className="primary wide" onClick={trace}>
        Analyze impact <ArrowRight />
      </button>
    </section>
  );
}

export function Impact({
  repo,
  f,
  pick,
}: {
  repo: Repo;
  f: Fn;
  pick: (n: string) => void;
}) {
  const paths = impact(repo, f.name),
    direct = paths.filter((p) => p.length === 1).length;
  const byName = new Map(repo.functions.map((f) => [f.name, f]));
  const files = new Set(paths.map((p) => byName.get(p[0].caller)!.file));
  return (
    <>
      <div className="stats three">
        {[
          [files.size, "Caller files"],
          [direct, "Direct callers"],
          [paths.length - direct, "Indirect callers"],
        ].map(([n, l]) => (
          <div key={l}>
            <small>{l}</small>
            <strong>{n}</strong>
          </div>
        ))}
      </div>
      <section className="panel">
        <h3>Potential impact on callers</h3>
        <p>
          {f.kind === "class" &&
            "Includes external callers of the class and its declared methods. "}
          These paths show where to review a change. Runtime behavior determines
          whether a caller breaks.
        </p>
        {!paths.length && <p>No callers were resolved for this symbol.</p>}
        {paths.map((path) => (
          <div key={path[0].caller} className="path">
            <div className="row between">
              <button
                className="plain"
                title="Inspect caller"
                onClick={() => pick(path[0].caller)}
              >
                {short(path[0].caller)} <ArrowUpRight />
              </button>
              <small>
                {path.length === 1 ? "Direct" : path.length + " hops"}
              </small>
            </div>
            <div className="row wrap">
              {path.map((e) => (
                <span className="row" key={e.caller}>
                  <a
                    className="mono"
                    href={link(repo, byName.get(e.caller)!, e.line)}
                    target="_blank"
                  >
                    {short(e.caller)} · L{e.line}
                  </a>
                  <ChevronRight />
                </span>
              ))}
              <b className="mono">
                {f.kind === "class" && path.at(-1)!.callee !== f.name
                  ? short(f.name) + "."
                  : ""}
                {short(path.at(-1)!.callee)}
              </b>
            </div>
          </div>
        ))}
      </section>
    </>
  );
}

function Result({ row, number, inspect }: { row: Hit; number?: number; inspect?: (name:string)=>void }) {
  return (
    <details className="hit">
      <summary>
        <FileCode2 />
        {number && <b>[{number}]</b>}{" "}
        {row.name === row.file.split("/").pop()
          ? "File"
          : number
            ? row.name
            : row.name}
        <small>
          {row.file} · {row.location ?? "L" + row.first_line}
          {!row.location && row.last_line && row.last_line !== row.first_line
            ? "–" + row.last_line
            : ""}
        </small>
      </summary>
      {row.path?.map((e) => (
        <a className="cite" key={e.url} target="_blank" href={e.url}>
          {short(e.caller)} → {short(e.callee)} · L{e.line} ↗
        </a>
      ))}
      <Code
        file={row.file}
        text={row.snippet}
        line={row.location ? 1 : row.first_line}
      />
      <div className="row wrap">
        {inspect && <button className="quiet" onClick={()=>inspect(row.name)}><GitFork />Open in graph</button>}
        <CopyButton text={row.snippet} label="Copy code" />
        <a href={row.url} target="_blank">
          View on GitHub ↗
        </a>
      </div>
    </details>
  );
}

function CopyButton({ text, label }: { text: string; label: string }) {
  const [state, setState] = useState("");
  useEffect(() => {
    if (!state) return;
    const timer = setTimeout(() => setState(""), 2400);
    return () => clearTimeout(timer);
  }, [state]);
  return (
    <button
      className="quiet"
      aria-live="polite"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setState("Copied");
        } catch {
          setState("Select text to copy");
        }
      }}
    >
      {state === "Copied" ? <Check /> : <Copy />}
      {state || label}
    </button>
  );
}

function Pending({ search, found }: { search: boolean; found: number }) {
  const [seconds, tick] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => tick((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, []);
  return (
    <div className="pending row">
      <LoaderCircle className="spin" />
      <span role="status">
        {search
          ? "Searching code…"
          : found
            ? "Checking " + found + " passages…"
            : "Looking for relevant code…"}
      </span>
      <small>{seconds}s</small>
    </div>
  );
}

function Response({
  item: h,
  inspect,
  search,
  reuse,
  busy,
}: {
  item: Answer;
  inspect?: (name: string) => void;
  search: boolean;
  reuse: (q: string) => void;
  busy: boolean;
}) {
  const [explanation, example] = h.strategy === "repository evidence" && h.answer.includes("\nPython example\n    ")
    ? h.answer.split("\nPython example\n    ", 2)
    : [h.answer, ""];
  return (
    <section className="panel response">
      <div className="row between wrap">
        <h3>{h.query}</h3>
        <div className="row wrap">
          <button
            className="quiet"
            disabled={busy}
            onClick={() => reuse(h.query)}
          >
            <Pencil />
            {search ? "Edit search" : "Edit question"}
          </button>
          {!search && (
            <CopyButton
              label="Copy answer"
              text={answerText(h.query, h.answer, h.citations)}
            />
          )}
        </div>
      </div>
      {!search && (
        <>
          <div className="row wrap">
            <span className="basis">{h.strategy === "partial trace" ? "Partial trace" : h.strategy === "source excerpts" ? "Related sources" : h.strategy === "local AI" || h.strategy === "remote AI" ? "Generated draft" : h.strategy === "clarify" ? "Choose a symbol" : !h.results.length ? "No supporting source" : /possible (match|implementation)/i.test(h.answer) ? "Possible matches" : "Source analysis"}</span>
            <small className="route">{h.tools.join(" → ")}</small>
          </div>
          {explanation.split("\n").map((line, j) =>
            line === "Resolved calls in the code graph" ||
            line === "One example from the call graph" ? (
              <h4 key={j}>{line}</h4>
            ) : (
              <p key={j}>
                {line.split(/(\[\d+\])/).map((s, k) => {
                  const link =
                    /^\[\d+\]$/.test(s) &&
                    h.citations?.[Number(s.slice(1, -1)) - 1];
                  return link ? (
                    <a
                      className="ref"
                      key={k}
                      title={link}
                      href={link}
                      target="_blank"
                      rel="noreferrer"
                    >
                      {s}
                    </a>
                  ) : (
                    s
                  );
                })}
              </p>
            ),
          )}
          {example && (
            <>
              <div className="row between wrap">
                <small>Python example · Review before running</small>
                <CopyButton label="Copy example" text={example.replace(/^    /gm, "")} />
              </div>
              <pre><code>{example.replace(/^    /gm, "")}</code></pre>
            </>
          )}
        </>
      )}
      {h.strategy === "clarify" && (
        <div className="row wrap">
          {h.results.map((r) => (
            <button
              key={r.name}
              disabled={busy}
              onClick={() =>
                reuse(
                  h.query.replace(/\b\w+(?:\.\w+)*\b/g, (token) =>
                    r.name.endsWith("." + token) ? r.name : token,
                  ),
                )
              }
            >
              {r.name}
            </button>
          ))}
        </div>
      )}
      {h.graph_target && inspect && (
        <button className="quiet" onClick={() => inspect(h.graph_target!)}>
          <GitFork />
          View {short(h.graph_target)} in graph
        </button>
      )}
      {!!h.results.length && (
        <h4>
          {search ? "Matching symbols" : "Sources"} · {h.results.length}
        </h4>
      )}
      {h.results.map((r, j) => (
        <Result
          key={r.url + j}
          row={r}
          inspect={search ? inspect : undefined}
          number={search || r.path ? undefined : j + 1}
        />
      ))}
    </section>
  );
}

export function Assistant({
  repo,
  search = false,
  request,
  inspect,
}: {
  repo: Repo;
  search?: boolean;
  request?: { query: string };
  inspect?: (name: string) => void;
}) {
  const key = "sources:v1:" + repo.snapshot;
  const [drafts, setDrafts] = useState(false);
  const [query, edit] = useState(""),
    [preview, show] = useState<Hit[]>([]),
    [history, set] = useState<Answer[]>(() =>
      search ? [] : (restore<Answer[]>(key) ?? []),
    ),
    [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [saved, save] = useState(true),
    [undo, stash] = useState<Answer[]>([]);
  const field = useRef<HTMLTextAreaElement>(null),
    job = useRef<AbortController | null>(null);
  useEffect(() => () => job.current?.abort(), []);
  const popular = useMemo(() => {
    const counts = new Map<string, number>();
    for (const edge of repo.calls)
      counts.set(edge.callee, (counts.get(edge.callee) || 0) + 1);
    const target =
      [...counts.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] ||
      repo.functions[0]?.name ||
      "";
    return repo.functions.filter((fn) => short(fn.name) === short(target))
      .length > 1
      ? target
      : short(target);
  }, [repo]);
  const inventory = repo.inventory;
  const notebooks = inventory?.files.filter((file) => file.endsWith(".ipynb")) ?? [];
  const hasModels = notebooks.some((file) => /forest|regression|classifier|svm|xgboost/i.test(file));
  const excluded = repo.warnings.filter((w) => w.includes("excluded from the browser index"));
  const prompts = search
    ? [
        { icon: Search, title: "Find a symbol", q: popular },
        ...(repo.repository.endsWith("/itsdangerous")
          ? [
              {
                icon: FileCode2,
                title: "Search by behavior",
                q: "Where is data encoded and decoded?",
              },
            ]
          : []),
      ]
    : [
        {
          icon: BookOpen,
          title: "Get oriented",
          q: "What does this repository do?",
        },
        ...(hasModels
          ? [{ icon: Workflow, title: "Identify models", q: "Which machine learning models are used?" }]
          : popular
            ? [{ icon: Workflow, title: "Find implementation", q: "Where is " + popular + " implemented?" }]
            : []),
        ...(inventory?.files.some((file) => file.endsWith(".csv"))
          ? [{ icon: FileCode2, title: "Explore data", q: "What columns are in the dataset?" }]
          : inventory?.tests
            ? [{ icon: FlaskConical, title: "Explore tests", q: "How is this project tested?" }]
            : []),
        ...(popular
          ? [
              {
                icon: GitFork,
                title: "Find callers",
                q: "What calls " + popular + "?",
              },
            ]
          : []),
      ];
  function update(items: Answer[]) {
    set(items);
    if (!search) save(remember(key, items.length ? items : null));
  }
  function reuse(value: string) {
    if (job.current) return;
    edit(value);
    fail("");
    field.current?.focus();
    field.current?.scrollIntoView({ block: "center" });
  }
  function stop() {
    const active = job.current;
    job.current = null;
    active?.abort();
    show([]);
    wait(false);
    field.current?.focus();
  }
  useEffect(() => {
    if (!request) return;
    stop();
    void ask(request.query, true);
  }, [request]);
  async function ask(value: string, standalone = false) {
    const q = value.trim();
    if (!q || job.current) return;
    const ctrl = new AbortController();
    job.current = ctrl;
    fail("");
    wait(true);
    edit(q);
    stash([]);
    try {
      const body = {
        snapshot: repo.snapshot,
        query: q,
        limit: 8,
        source_only: !drafts,
        previous: search || standalone ? undefined : history[0]?.query,
      };
      const res = search
        ? await api<Answer>("search", body, ctrl.signal)
        : await chat(
            body,
            (hits) => {
              if (job.current === ctrl) show(hits);
            },
            ctrl.signal,
          );
      if (ctrl.signal.aborted) return;
      update([res, ...(search ? [] : history)].slice(0, 12));
      edit("");
    } catch (e) {
      if (!ctrl.signal.aborted) fail(errorMessage(e));
    } finally {
      if (job.current === ctrl) {
        job.current = null;
        wait(false);
        show([]);
      }
    }
  }
  return (
    <div className="conversation">
      <section className="panel ask">
        <div className="row between wrap context">
          <div className="row">
            <span className="glyph">{search ? <Search /> : <Sparkles />}</span>
            <div>
              <strong>
                {search
                  ? "Search code"
                  : "Ask about " + repo.repository.split("/")[1]}
              </strong>
              <small>
                {search
                  ? repo.functions.length +
                    " symbols · Search by name or behavior"
                  : (repo.assistant_files ?? repo.stats.indexed_files) +
                    " files · Answers include links to GitHub"}
              </small>
            </div>
          </div>
          {!!excluded.length && (
            <small role="status">Partial coverage · {excluded[0]}{excluded.length > 1 && " See all indexing warnings below."}</small>
          )}
          {!search && !!history.length && (
            <div className="row wrap">
              <button
                className="quiet"
                disabled={busy}
                onClick={() => {
                  const text = [
                    repo.repository + " @ " + repo.commit,
                    ...[...history]
                      .reverse()
                      .map((h) => answerText(h.query, h.answer, h.citations)),
                  ].join("\n\n────────────────────────\n\n");
                  const anchor = document.createElement("a");
                  anchor.href = URL.createObjectURL(
                    new Blob([text], { type: "text/plain;charset=utf-8" }),
                  );
                  anchor.download =
                    repo.repository.split("/")[1] +
                    "-" +
                    repo.commit.slice(0, 7) +
                    "-answers.txt";
                  anchor.click();
                  setTimeout(() => URL.revokeObjectURL(anchor.href), 10000);
                }}
              >
                <Download />
                Export chat
              </button>
              <button
                className="quiet"
                disabled={busy}
                onClick={() => {
                  stash(history);
                  update([]);
                  reuse("");
                }}
              >
                <Trash2 />
                Clear chat
              </button>
            </div>
          )}
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            ask(query);
          }}
        >
          <textarea
            ref={field}
            required
            readOnly={busy}
            aria-label={search ? "Search code" : "Question"}
            maxLength={500}
            rows={2}
            placeholder={
              search
                ? "Describe the code you want to find…"
                : history.length
                  ? "Ask a follow-up about the last question…"
                  : "Ask about the README, a Python symbol or its callers…"
            }
            value={query}
            onChange={(e) => {
              edit(e.target.value);
              fail("");
            }}
            onKeyDown={(e) => {
              if (
                e.key === "Enter" &&
                !e.shiftKey &&
                !e.nativeEvent.isComposing
              ) {
                e.preventDefault();
                ask(query);
              }
            }}
          />
          <div className="row between">
            <small>
              {query.length > 390 ? (
                query.length + " / 500"
              ) : (
                <>
                  <kbd>Enter</kbd> to send{" "}
                  <span>· Shift + Enter for a new line</span>
                </>
              )}
            </small>
            {busy ? (
              <button
                key="stop"
                type="button"
                onClick={(event) => {
                  // Prevent the browser from submitting when React restores the Ask button.
                  event.preventDefault();
                  stop();
                }}
              >
                <Square />
                Stop waiting
              </button>
            ) : (
              <button
                key="ask"
                type="submit"
                disabled={!query.trim()}
                className="primary"
              >
                {search ? "Search" : "Ask"}
                {search ? <Search /> : <ArrowUp />}
              </button>
            )}
          </div>
        </form>
        <span className="sr-only" role="status">
          {!busy && history.length > 0
            ? (search ? "Results ready" : "Answer ready") +
              ". " +
              history[0].results.length +
              " sources below."
            : ""}
        </span>
        {busy && hosted && <p role="status">Analyzing in your browser… The first request loads the Python runtime.</p>}
        {busy && !hosted && <Pending search={search} found={preview.length} />}
        {error && (
          <div role="alert" className="row wrap error">
            {error}
            <button onClick={() => ask(query)}>Retry</button>
          </div>
        )}
        {!!undo.length && (
          <div className="row" role="status">
            Chat cleared
            <button
              className="quiet"
              onClick={() => {
                update(undo);
                stash([]);
              }}
            >
              Undo
            </button>
          </div>
        )}
        {!search && !busy && (
          <small className="storage">
            {saved
              ? "Saved in this tab. Check the numbered links against the indexed commit."
              : "Tab storage is full. Copy answers before refreshing."}
          </small>
        )}
        {!search && (
          <p>
            {hosted ? "Answers use the indexed source and static analysis. Check each claim against the linked code." : "Ask about Python, notebooks and indexed documents. Use Code search for JavaScript and TypeScript."}
            </p>
        )}
        {!search && !hosted && (
          <p className="draft-choice">
            <label><input type="checkbox" checked={drafts} disabled={busy} onChange={e=>setDrafts(e.target.checked)} /> Allow experimental AI drafts</label>
            <small>{drafts ? "Requires a model. It receives your question and selected passages. Check claims against the source." : "Uses indexed sources and static analysis. No generated drafts."}</small>
          </p>
        )}
        {!!repo.warnings.length && (
          <details className="warnings">
            <summary>{repo.warnings.length} indexing warnings</summary>
            {repo.warnings.map((w, i) => (
              <p key={i}>{w}</p>
            ))}
          </details>
        )}
      </section>
      {!busy && !history.length && (
        <>
          <h2 className="prompt-title">Try a question</h2>
          <div className="prompts">
            {prompts.map(({ icon: Icon, title, q }) => (
              <button key={q} onClick={() => ask(q)}>
                <Icon />
                <strong>{title}</strong>
                <span>{q}</span>
                <ArrowUpRight />
              </button>
            ))}
          </div>
        </>
      )}
      {busy && !!preview.length && (
        <section className="panel response">
          <h3>Source preview</h3>
          <p>Inspect the matching passages.</p>
          {preview.map((r, i) => (
            <Result key={i} row={r} />
          ))}
        </section>
      )}
      {history.map((h, i) => (
        <Response
          key={history.length - i + h.query}
          item={h}
          inspect={inspect}
          search={search}
          reuse={reuse}
          busy={busy}
        />
      ))}
    </div>
  );
}
const methods = ["search", "ask", "route"] as const;
const captions = {
  search: "Vector baseline",
  ask: "Graph expansion",
  route: "Auto routing",
};
const pct = (value: number) => (value * 100).toFixed(1) + "%";
type Case = (typeof bench.cases)[number];
function aggregate(rows: Case[], method: (typeof methods)[number]) {
  const times = rows.flatMap((r) => r[method].ms).sort((a, b) => a - b);
  const mid = Math.floor(times.length / 2);
  const avg = (k: "hit1" | "recall" | "rr") =>
    rows.reduce((sum, r) => sum + r[method][k], 0) / rows.length;
  return {
    hit1: avg("hit1"),
    recall: avg("recall"),
    rr: avg("rr"),
    median: times.length % 2 ? times[mid] : (times[mid - 1] + times[mid]) / 2,
    p95: times[Math.ceil(times.length * 0.95) - 1],
  };
}
export function Evaluation() {
  const [repo, select] = useState(""),
    [group, filter] = useState(""),
    [misses, onlyMisses] = useState(false);
  const rows = bench.cases.filter(
    (r) => (!repo || r.repository === repo) && (!group || r.group === group),
  );
  const project = bench.projects.find((p) => p.repository === repo);
  const shown = rows.filter((r) => !misses || !r.route.hit1);
  const data = methods.map((m) => ({ m, ...aggregate(rows, m) }));
  return (
    <>
      <section className="panel evidence-report">
        <small className="route">HELD-OUT REVIEW · v0.25 · SIX REPOSITORIES</small>
        <h2>Finding the code and explaining it</h2>
        <p>We checked search and chat separately on the same 18 questions. The top-five metric checks for a specific implementation. Clarity covers 12 behavior and tracing questions.</p>
        <div className="scoreline">{[["17/18","Top five search hits"],["9/18","Complete code answers"],["2/12","Clear explanations"]].map(([v,label])=><div key={label}><strong>{v}</strong><small>{label}</small></div>)}</div>
        <p>Twelve questions named a symbol. For the six feature descriptions, the target ranked first twice and appeared among the first five results on five queries. A reviewer checked answers against the pinned source.</p>
        <p>These measurements predate the source-first default. The earlier development benchmarks below use different projects and scoring rules.</p>
      </section>
      <details className="older-results"><summary>Explore earlier development benchmarks</summary>
      <Quality />
      <section className="panel evaluation">
        <div className="row between wrap">
          <h3>Retrieval benchmark</h3>
          <small>
            {rows.length} questions · {bench.repeats} timed runs per strategy
          </small>
        </div>
        <p>
          Recorded results on pinned Python repositories. Generation, network
          time and indexing are excluded.
        </p>
        <div className="row wrap bench-filters">
          <select
            aria-label="Benchmark repository"
            value={repo}
            onChange={(e) => select(e.target.value)}
          >
            <option value="">All repositories</option>
            {bench.projects.map((p) => (
              <option key={p.repository}>{p.repository}</option>
            ))}
          </select>
          <select
            aria-label="Question type"
            value={group}
            onChange={(e) => filter(e.target.value)}
          >
            <option value="">All question types</option>
            {Object.keys(bench.groups).map((k) => (
              <option key={k} value={k}>
                {k[0].toUpperCase() + k.slice(1)}
              </option>
            ))}
          </select>
          {project && (
            <a
              href={
                "https://github.com/" +
                project.repository +
                "/tree/" +
                project.commit
              }
              target="_blank"
            >
              {project.commit.slice(0, 7)} ↗
            </a>
          )}
        </div>
        <div className="charts">
          {(["hit1", "recall"] as const).map((field, i) => (
            <div className="metric" key={field}>
              <h3>{i ? "Mean Recall@5" : "Top result hit rate"}</h3>
              {data.map((d) => (
                <div key={d.m}>
                  <span>{captions[d.m]}</span>
                  <div>
                    <i style={{ width: pct(d[field]) }} />
                  </div>
                  <strong>{pct(d[field])}</strong>
                </div>
              ))}
            </div>
          ))}
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Strategy</th>
                <th title="Mean reciprocal rank at five">MRR@5</th>
                <th>Median</th>
                <th>p95</th>
              </tr>
            </thead>
            <tbody>
              {data.map((d) => (
                <tr key={d.m}>
                  <td>{captions[d.m]}</td>
                  <td>{d.rr.toFixed(3)}</td>
                  <td>{d.median.toFixed(2)} ms</td>
                  <td>{d.p95.toFixed(2)} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          {project
            ? project.repository === "hukkin/tomli"
              ? "Tomli was reserved until after router tuning."
              : "This repository informed router tuning."
            : "Requests and python-dotenv informed routing changes. Tomli was evaluated afterward."}{" "}
          Scores measure retrieval against hand-labeled functions.
        </p>
      </section>
      <section className="panel">
        <div className="row wrap between">
          <h3>Question breakdown</h3>
          <label>
            <input
              type="checkbox"
              checked={misses}
              onChange={(e) => onlyMisses(e.target.checked)}
            />{" "}
            Only first-result misses for auto routing (
            {rows.filter((r) => !r.route.hit1).length})
          </label>
        </div>
        {!shown.length && <p>No misses in this selection.</p>}
        {shown.map((c) => (
          <details className="hit" key={c.question}>
            <summary>
              {c.question}
              <small>
                {c.repository} · {c.group}
              </small>
            </summary>
            <p>Expected functions</p>
            <code>{c.labels.join(", ")}</code>
            {methods.map((m) => (
              <div key={m}>
                <p>
                  {captions[m]} · Recall@5 {pct(c[m].recall)}
                </p>
                <ol>
                  {c[m].names.map((n, i) => (
                    <li key={i}>
                      <code className={c.labels.includes(n) ? "relevant" : ""}>
                        {n}
                      </code>
                    </li>
                  ))}
                </ol>
              </div>
            ))}
          </details>
        ))}
      </section>
      </details>
    </>
  );
}
