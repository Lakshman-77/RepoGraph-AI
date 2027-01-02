import { relationships } from "./network";
import { Overview } from "./Overview";
import { restore, remember, errorMessage, saveRecent } from "./experience";
import { useEffect, useState, useRef, useMemo } from "react";
import { createRoot } from "react-dom/client";
import {
  LayoutDashboard,
  MessagesSquare,
  Network,
  Waypoints,
  Search,
  ChartNoAxesCombined,
  FolderGit2,
  ChevronsUpDown,
  Plus,
  BookOpen,
  Files,
  Boxes,
  Braces,
  GitFork,
  GitCommitHorizontal,
  ExternalLink,
  Menu,
} from "lucide-react";
import "@fontsource-variable/inter/index.css";
import "@fontsource/jetbrains-mono/latin-400.css";
import "./style.css";
import { Logo, Landing } from "./Landing";
import { type Repo, api, link, hosted } from "./model";
import { Graph } from "./Graph";
import { Assistant, Evaluation, Impact, Inspector } from "./Views";

const pages = [
  "Overview",
  "Source assistant",
  "Knowledge graph",
  "Impact analysis",
  "Code search",
  "Evaluation",
];
const icons = [
  LayoutDashboard,
  MessagesSquare,
  Network,
  Waypoints,
  Search,
  ChartNoAxesCombined,
];
function Workspace({ repo: raw, close }: { repo: Repo; close: () => void }) {
  const repo = useMemo(
    () =>
      raw.graph
        ? { ...raw, functions: raw.graph.symbols, calls: raw.graph.calls }
        : raw,
    [raw],
  );
  const [kind, selectKind] = useState("all");
  const initial = () => {
    const index =
      location.hash === "#evaluation" ? 5 : (history.state?.page ?? 0);
    if (
      !Number.isInteger(index) ||
      !pages[index] ||
      (index === 4 && !repo.functions.length) ||
      (!repo.functions.length && index !== 0 && index !== 1 && index !== 5)
    )
      return 1;
    return index;
  };
  const [page, go] = useState(initial),
    [menu, toggle] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);
  const sidebar = useRef<HTMLElement>(null);
  useEffect(() => {
    function back() {
      go(initial());
      toggle(false);
    }
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, []);
  useEffect(() => {
    if (!menu) return;
    sidebar.current?.querySelector<HTMLButtonElement>(".current")?.focus();
    function escape(e: KeyboardEvent) {
      if (e.key === "Escape") {
        toggle(false);
        requestAnimationFrame(() => menuButton.current?.focus());
      }
    }
    const desktop = matchMedia("(min-width: 951px)");
    const resize = () => {
      if (desktop.matches) toggle(false);
    };
    desktop.addEventListener("change", resize);
    window.addEventListener("keydown", escape);
    return () => {
      desktop.removeEventListener("change", resize);
      window.removeEventListener("keydown", escape);
    };
  }, [menu]);
  const counts = new Map<string, number>();
  for (const edge of repo.calls)
    counts.set(edge.callee, (counts.get(edge.callee) || 0) + 1);
  const [active, pick] = useState<string>(() => {
    const stored = restore<string>("focus:" + repo.snapshot);
    return (
      repo.functions.find((fn) => fn.name === stored)?.name ||
      [...counts.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] ||
      repo.functions[0]?.name ||
      ""
    );
  });
  useEffect(() => {
    remember("focus:" + repo.snapshot, active);
  }, [active, repo.snapshot]);
  const f = repo.functions.find((fn) => fn.name === active)!;
  const [filter, search] = useState("");
  const related = relationships(repo, active);
  const matches = repo.functions.filter(
    (fn) =>
      (kind === "all" || fn.kind === kind) &&
      (fn.name + " " + fn.file)
        .toLowerCase()
        .includes(filter.trim().toLowerCase()),
  );
  const stats = [
    [
      "Methods",
      repo.functions.filter((fn) => fn.kind === "method").length,
      Files,
    ],
    [
      "Top-level functions",
      repo.functions.filter((f) => f.kind === "function").length,
      Braces,
    ],
    ["Classes", repo.functions.filter((f) => f.kind === "class").length, Boxes],
    ["Call sites", repo.calls.length, GitFork],
  ] as const;
  const navigate = (i: number) => {
    if (i !== page)
      history.pushState(
        { page: i, snapshot: repo.snapshot },
        "",
        repo.demo
          ? i === 5
            ? "#evaluation"
            : "#demo"
          : hosted ? "#repo/" + repo.repository : "#workspace/" + repo.snapshot,
      );
    if (menu) requestAnimationFrame(() => menuButton.current?.focus());
    go(i);
    toggle(false);
    window.scrollTo(0, 0);
  };
  const graph = !!f && (page === 0 || page === 2);
  const [request, send] = useState<{ query: string }>();
  const explain = (query: string) => {
    navigate(1);
    send({ query });
  };
  const inspect = (name: string) => {
    selectKind("all");
    pick(name);
    search("");
    navigate(2);
  };
  return (
    <div className={"workspace " + (menu ? "expanded" : "")}>
      {menu && (
        <button
          className="veil"
          aria-label="Dismiss menu"
          onClick={() => toggle(false)}
        />
      )}
      <aside ref={sidebar} id="workspace-navigation" aria-label="Workspace">
        <button className="plain brand" onClick={close}>
          <Logo />
        </button>
        <button className="project" onClick={close}>
          <FolderGit2 />
          <span>{repo.repository.split("/")[1]}</span>
          {!hosted && <ChevronsUpDown />}
        </button>
        <small className="section">Workspace</small>
        {[0,4,2,3,1,5].map((i) => {
          const p = pages[i];
          if (i === 4 && !repo.functions.length) return null;
          if (!repo.functions.length && i !== 0 && i !== 1 && i !== 5)
            return null;
          const Icon = icons[i];
          return (
            <button
              key={p}
              aria-current={page === i ? "page" : undefined}
              onClick={() => navigate(i)}
              className={page === i ? "current" : ""}
            >
              <Icon />
              {p}
            </button>
          );
        })}
        <div className="bottom">
          {hosted ? (
            <>
              <button onClick={close}><Plus /> New repository</button>
              <a href="https://github.com/Lakshman-77/RepoGraph-AI" target="_blank" rel="noreferrer"><BookOpen /> View on GitHub <ExternalLink /></a>
              {repo.demo && <a href="./itsdangerous-license.txt" target="_blank" rel="noreferrer">Source license</a>}
            </>
          ) : <>
          <button onClick={close}>
            <Plus />
            New repository
          </button>
          <a target="_blank" href="/docs">
            <BookOpen />
            API docs
            <ExternalLink />
          </a>
          </>}
        </div>
      </aside>
      <div className="frame" inert={menu}>
        <header>
          <button
            ref={menuButton}
            aria-controls="workspace-navigation"
            aria-expanded={menu}
            className="mobile"
            aria-label="Open menu"
            onClick={() => toggle(true)}
          >
            <Menu />
          </button>
          <FolderGit2 />
          <span>{repo.repository}</span>
          <small>/</small>
          <strong>{pages[page]}</strong>
          <a
            href={
              "https://github.com/" + repo.repository + "/tree/" + repo.commit
            }
            target="_blank"
          >
            <GitCommitHorizontal />
            {repo.commit.slice(0, 7)}
            <ExternalLink />
          </a>
        </header>
        <main className={page === 1 || page === 4 ? "reading" : undefined}>
          <div className="row between wrap title">
            <h1>{page === 0 ? "Repository overview" : pages[page]}</h1>
            {page !== 5 && (
              <span className="indexed">
                <i /> {hosted ? "Live demo" : "Indexed"}
              </span>
            )}
          </div>
          {page === 0 && (
            <>
              {hosted && !repo.demo && <div className="demo-guide"><div><strong>Explore {repo.repository}</strong><p>Ask about the README, Python code or notebooks. Answers link to the indexed revision.</p></div><button className="quiet" onClick={() => navigate(1)}>Ask a question</button></div>}
              {hosted && repo.demo && <div className="demo-guide">
                <div><strong>What could a change to Serializer.loads affect?</strong>
                  <p>Follow callers in ItsDangerous, compare tests with library code and inspect the source at the indexed commit.</p>
                </div>
                <button className="quiet" onClick={() => inspect("itsdangerous.serializer.Serializer.loads")}>Trace Serializer.loads →</button>
              </div>}
              <Overview repo={repo} inspect={inspect} ask={explain} />
              {!!repo.functions.length && (
                <div className="stats">
                  {stats.map(([label, value, Icon]) => (
                    <div key={label}>
                      <span>
                        <Icon />
                      </span>
                      <small>{label}</small>
                      <strong>{value}</strong>
                    </div>
                  ))}
                </div>
              )}
              {!!repo.warnings.length && (
                <details className="warnings" open={repo.warnings.some((msg) => msg.includes("excluded from the browser index"))}>
                  <summary>{repo.warnings.length} indexing warnings</summary>
                  {repo.warnings.map((msg, i) => (
                    <p key={i}>{msg}</p>
                  ))}
                </details>
              )}
            </>
          )}
          {(page === 2 || page === 3) && (
            <div className="row wrap toolbar">
              <select
                aria-label="Symbol type"
                value={kind}
                onChange={(e) => {
                  selectKind(e.target.value);
                  search("");
                  const first = repo.functions.find(
                    (fn) => fn.kind === e.target.value,
                  );
                  if (first) pick(first.name);
                }}
              >
                <option value="all">All symbols</option>
                {(["class", "method", "function"] as const).map((t) => {
                  const count = repo.functions.filter(
                    (fn) => fn.kind === t,
                  ).length;
                  return (
                    <option key={t} value={t} disabled={!count}>
                      {t === "class"
                        ? "Classes"
                        : t === "method"
                          ? "Methods"
                          : "Functions"}{" "}
                      ({count})
                    </option>
                  );
                })}
              </select>
              <div className="row">
                <Search />
                <input
                  aria-label="Filter symbols"
                  value={filter}
                  placeholder="Find a symbol or file"
                  onChange={(e) => search(e.target.value)}
                />
              </div>
              <select
                aria-label="Select symbol"
                value={active}
                onChange={(e) => {
                  pick(e.target.value);
                  search("");
                }}
              >
                {!matches.includes(f) && (
                  <option value={f.name}>{f.name}</option>
                )}
                {matches.map((fn) => (
                  <option value={fn.name} key={fn.name}>
                    {fn.name}
                  </option>
                ))}
              </select>
              {filter && (
                <div className="matches">
                  {matches.slice(0, 10).map((fn) => (
                    <button
                      key={fn.name}
                      onClick={() => {
                        pick(fn.name);
                        search("");
                      }}
                    >
                      {fn.name}
                    </button>
                  ))}
                  {!matches.length && "No matching symbols"}
                </div>
              )}
            </div>
          )}
          {graph && (
            <div className={"split " + (page === 2 ? "large" : "")}>
              <Graph
                key={page}
                repo={repo}
                active={active}
                pick={(name) => {
                  selectKind("all");
                  pick(name);
                  search("");
                }}
                expand={page === 0 ? () => navigate(2) : undefined}
              />
              <Inspector
                key={active}
                repo={repo}
                f={f}
                inspect={inspect}
                explain={() =>
                  explain("Explain " + f.name + " and how it works.")
                }
                trace={() => navigate(3)}
              />
            </div>
          )}
          {page === 2 && related.length > 0 && (
            <section className="panel connections">
              <h3>Relationships · {related.length}</h3>
              <p>
                Dashed links show class and UI relationships or possible HTTP
                matches. Call counts exclude these links.
              </p>
              <div className="site-list">
                {related.map((r) => {
                  const name = r.from === active ? r.to : r.from;
                  const node = repo.functions.find((fn) => fn.name === name)!;
                  return (
                    <div
                      className="site"
                      key={[name, r.label, r.line].join("-")}
                    >
                      <span>{r.label}</span>
                      <button className="plain" onClick={() => inspect(name)}>
                        {name}
                      </button>
                      <a
                        href={link(
                          repo,
                          r.file ? { ...node, file: r.file } : node,
                          r.line,
                        )}
                        target="_blank"
                      >
                        {r.file ?? node.file} · L{r.line ?? node.line} ↗
                      </a>
                    </div>
                  );
                })}
              </div>
            </section>
          )}
          {page === 2 && (
            <section className="panel connections">
              <h3>Direct call sites</h3>
              <p>
                Arrows point from the caller to the function it calls. Select a
                name to refocus or a line to open GitHub. This list includes
                tests and all resolved direct calls.
              </p>
              <div className="site-list">
                {repo.calls
                  .filter((e) => e.caller === active || e.callee === active)
                  .map((e) => {
                    const source = repo.functions.find(
                      (fn) => fn.name === e.caller,
                    )!;
                    const other = e.caller === active ? e.callee : e.caller;
                    return (
                      <div className="site" key={JSON.stringify(e)}>
                        <span>
                          {e.caller === active ? "Calls" : "Called by"}
                        </span>
                        <button
                          className="plain"
                          onClick={() => inspect(other)}
                        >
                          {other}
                        </button>
                        <a href={link(repo, source, e.line)} target="_blank">
                          {source.file} · L{e.line} ↗
                        </a>
                      </div>
                    );
                  })}
              </div>
              {!repo.calls.some(
                (e) => e.caller === active || e.callee === active,
              ) && (
                <small>
                  No calls were resolved. External libraries and dynamic calls
                  are outside this graph.
                </small>
              )}
            </section>
          )}
          <div hidden={page !== 1}>
            <Assistant repo={repo} request={request} inspect={inspect} />
          </div>
          {page === 3 && (
            <Impact
              repo={repo}
              f={f}
              pick={(n) => {
                selectKind("all");
                pick(n);
                navigate(2);
              }}
            />
          )}
          {!!repo.functions.length && (
            <div hidden={page !== 4}>
              <Assistant search repo={repo} inspect={inspect} />
            </div>
          )}
          {page === 5 && <Evaluation />}
        </main>
      </div>
    </div>
  );
}
function App() {
  const [repo, set] = useState<Repo | null>(null),
    [loading, load] = useState(!!location.hash),
    [message, notify] = useState("");
  const current = useRef<Repo | null>(null);
  useEffect(() => {
    let active: AbortController | undefined;
    function reopen() {
      active?.abort();
      notify("");
      const id =
        /^#workspace\/([a-f0-9]{64})$/.exec(location.hash)?.[1] ||
        (location.hash === "#workspace" ? history.state?.snapshot : null);
      const name = hosted && location.hash.startsWith("#repo/") ? location.hash.slice(6) : "";
      if (name || (!hosted && id) || location.hash === "#demo" || location.hash === "#evaluation") {
        if (name ? current.current?.repository === name && !current.current?.demo : id ? current.current?.snapshot === id : current.current?.demo) {
          set(current.current);
          load(false);
          return;
        }
        set(null);
        const ctrl = new AbortController();
        active = ctrl;
        load(true);
        api<Repo>(name ? "workspace" : id ? "workspace/" + id : "demo", name ? {url:name} : undefined, ctrl.signal)
          .then((r) => {
            if (!ctrl.signal.aborted) {
              current.current = r;
              set(r);
            }
          })
          .catch((e) => {
            if (!ctrl.signal.aborted) notify(errorMessage(e));
          })
          .finally(() => {
            if (!ctrl.signal.aborted) load(false);
          });
      } else {
        set(null);
        load(false);
      }
    }
    reopen();
    window.addEventListener("popstate", reopen);
    return () => {
      active?.abort();
      window.removeEventListener("popstate", reopen);
    };
  }, []);
  function open(r: Repo | null) {
    notify("");
    if (r) {
      current.current = r;
      if (!hosted && !r.demo) saveRecent(r);
    }
    set(r);
    history.pushState(
      r ? { page: 0, snapshot: r.snapshot } : null,
      "",
      r ? (r.demo ? "#demo" : hosted ? "#repo/" + r.repository : "#workspace/" + r.snapshot) : "/",
    );
    window.scrollTo(0, 0);
  }
  return (
    <>
      {message && (
        <div className="notice" role="status">
          {message}
          <button onClick={() => notify("")}>Dismiss</button>
        </div>
      )}
      {repo ? (
        <Workspace key={repo.snapshot} repo={repo} close={() => hosted ? location.assign(location.pathname) : open(null)} />
      ) : loading ? (
        <div className="opening" role="status">
          Opening workspace…
        </div>
      ) : (
        <Landing open={open} />
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
