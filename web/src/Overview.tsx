import { SourceReader } from "./SourceReader";
import { useEffect, useState } from "react";
import {
  FileText,
  ArrowUpRight,
  Folder,
  Braces,
  BookOpen,
  Sparkles,
} from "lucide-react";
import { type Inventory, type Repo, api, short, hosted } from "./model";
import { hubs } from "./network";
import { errorMessage } from "./experience";

const palette = [
  "#62e9ca",
  "#77b6ff",
  "#b39bff",
  "#ffc183",
  "#f188ab",
  "#91a1b4",
];
export function Overview({
  repo,
  inspect,
  ask,
}: {
  repo: Repo;
  inspect: (name: string) => void;
  ask: (question: string) => void;
}) {
  const [info, set] = useState<Inventory | undefined>(repo.inventory),
    [error, fail] = useState(""),
    [attempt, retry] = useState(0);
  useEffect(() => {
    if (repo.inventory) return;
    const ctrl = new AbortController();
    fail("");
    api<Inventory>("overview/" + repo.snapshot, undefined, ctrl.signal)
      .then((data) => {
        if (!ctrl.signal.aborted) set(data);
      })
      .catch((e) => {
        if (!ctrl.signal.aborted) fail(errorMessage(e));
      });
    return () => ctrl.abort();
  }, [repo.snapshot, repo.inventory, attempt]);
  const [filter, search] = useState(""),
    [file, open] = useState("");
  const top = hubs(repo).slice(0, 5);
  const folders = new Map<string, string[]>();
  for (const file of info?.files ?? []) {
    if (!file.toLowerCase().includes(filter.trim().toLowerCase())) continue;
    const root = file.includes("/") ? file.split("/")[0] + "/" : "Root files";
    if (!folders.has(root)) folders.set(root, []);
    folders.get(root)!.push(file);
  }
  const types = Object.entries(info?.types ?? {});
  const leading = types.slice(0, 5);
  const remainder = types.slice(5).reduce((sum, item) => sum + item[1], 0);
  const groups =
    types.length <= 6
      ? types
      : [...leading, ["Remaining files", remainder] as [string, number]];
  return (
    <>
      <div className="panel repo-intro">
        <div>
          <h2>
            <BookOpen />
            {repo.repository}
          </h2>
          {info?.readme && (
            <p>
              {info.readme.text}{" "}
              <a href={info.readme.url} target="_blank" rel="noreferrer">
                README <ArrowUpRight />
              </a>
            </p>
          )}
          {error ? (
            <div role="alert" className="row wrap error">
              {error}
              <button onClick={() => retry((n) => n + 1)}>Retry</button>
            </div>
          ) : !info ? (
            <p role="status">Reading indexed files…</p>
          ) : (
            <small>
              {info.files.length} files with content · {info.tests} test files ·{" "}
              {repo.stats.indexed_files + (repo.stats.web_files ?? 0)} parsed
              source files
            </small>
          )}
        </div>
        <button
          className="primary"
          onClick={() => ask(hosted ? "What does this repository do?" : "How does this repository work?")}
        >
          <Sparkles />
          Explain project
        </button>
      </div>
      {Boolean(repo.graph?.routes?.length) && (
        <section className="panel route-list">
          <div className="row between wrap">
            <h3>API routes · {repo.graph!.routes!.length}</h3>
            <button className="quiet" onClick={() => ask("List API routes")}>
              Ask about routes
            </button>
          </div>
          <p>
            Select a route for source evidence or open its handler in the graph.
          </p>
          <div className="site-list">
            {repo.graph!.routes!.map((r, i) => (
              <div className="site" key={i}>
                <span>{r.framework}</span>
                <button
                  className="plain"
                  onClick={() =>
                    ask("Who handles " + r.method + " " + r.path + "?")
                  }
                >
                  {r.method} {r.path}
                </button>
                <button className="plain" onClick={() => inspect(r.handler)}>
                  {r.handler} ↗
                </button>
              </div>
            ))}
          </div>
        </section>
      )}
      <div className="overview-grid">
        <section className="panel inventory">
          <h3>Files by type</h3>
          {info && (
            <>
              <div className="typebar" aria-hidden>
                {groups.map(([t, count], i) => (
                  <span
                    key={t}
                    style={{ flex: count, background: palette[i] }}
                  />
                ))}
              </div>
              <div className="types">
                {groups.map(([t, count], i) => (
                  <span key={t}>
                    <i style={{ background: palette[i] }} />
                    {t} <b>{count}</b>
                  </span>
                ))}
              </div>
              <h3>Browse indexed files</h3>
              <input
                type="search"
                aria-label="Filter indexed files"
                placeholder="Find a file by name or path"
                value={filter}
                onChange={(e) => search(e.target.value)}
              />
              {!folders.size && <p>No files match this path.</p>}
              {file && (
                <SourceReader
                  repo={repo}
                  file={file}
                  inspect={inspect}
                  close={() => open("")}
                />
              )}
              <div className="folder-list">
                {[...folders]
                  .sort((a, b) => b[1].length - a[1].length)
                  .map(([folder, files]) => (
                    <details key={folder} open={!!filter.trim()}>
                      <summary>
                        <Folder />
                        {folder}
                        <small>{files.length}</small>
                      </summary>
                      {files.map((file) => (
                        <button
                          className="file-link"
                          key={file}
                          onClick={() => open(file)}
                        >
                          <FileText />
                          {file}
                        </button>
                      ))}
                    </details>
                  ))}
              </div>
            </>
          )}
        </section>
        <section className="panel hubs">
          <h3>{top.length ? "Most called symbols" : "Explore the project"}</h3>
          {top.length ? (
            <>
              <p>Ranked by distinct callers in the code graph.</p>
              {top.map(({ fn, count }) => (
                <button key={fn.name} onClick={() => inspect(fn.name)}>
                  <Braces />
                  <span>
                    {fn.owner ? short(fn.owner) + "." : ""}
                    {short(fn.name)}
                    <small>
                      {fn.file} · L{fn.line}
                    </small>
                  </span>
                  <b>
                    {count} {count === 1 ? "caller" : "callers"}
                  </b>
                  <ArrowUpRight />
                </button>
              ))}
            </>
          ) : (
            <>
              <p>
                No calls between symbols were resolved. You can still browse
                files and ask about the indexed source.
              </p>
              <button onClick={() => ask("How is this project tested?")}>
                Explore tests <ArrowUpRight />
              </button>
            </>
          )}
        </section>
      </div>
    </>
  );
}
