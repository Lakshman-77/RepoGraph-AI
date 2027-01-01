import { useRef, useState, useEffect } from "react";
import { ArrowUpRight, X, Network } from "lucide-react";
import { type Repo, api, link } from "./model";
import { errorMessage } from "./experience";

export function SourceReader({
  repo,
  file,
  close,
  inspect,
}: {
  repo: Repo;
  file: string;
  close: () => void;
  inspect: (name: string) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [lines, set] = useState<string[]>([]),
    [error, fail] = useState(""),
    [attempt, retry] = useState(0);
  const symbols = repo.functions.filter((fn) => fn.file === file);
  const extracted = /\.(ipynb|csv|tsv|pdf)$/i.test(file);
  const url = link(repo, { name: file, file, line: 1 }).replace(
    /#L1$/,
    extracted ? "" : "#L1",
  );
  useEffect(() => {
    const ctrl = new AbortController();
    dialog.current?.showModal();
    fail("");
    api<{ lines: string[] }>(
      "source/" + repo.snapshot + "?path=" + encodeURIComponent(file),
      undefined,
      ctrl.signal,
    )
      .then((data) => {
        if (!ctrl.signal.aborted) set(data.lines);
      })
      .catch((e) => {
        if (!ctrl.signal.aborted) fail(errorMessage(e));
      });
    return () => ctrl.abort();
  }, [repo.snapshot, file, attempt]);
  return (
    <dialog
      className="reader"
      aria-label={"Source for " + file}
      ref={dialog}
      onClose={close}
    >
      <div className="row between">
        <div>
          <small>
            {extracted ? "Extracted evidence" : "Indexed source"} ·{" "}
            {repo.commit.slice(0, 7)}
          </small>
          <h3>{file}</h3>
        </div>
        <button
          className="quiet"
          aria-label="Close source"
          onClick={() => dialog.current?.close()}
        >
          <X />
        </button>
      </div>
      <div className="row wrap">
        {!!symbols.length && (
          <>
            <Network />
            <select
              aria-label="Inspect symbol in graph"
              value=""
              onChange={(e) => {
                if (e.target.value) {
                  dialog.current?.close();
                  inspect(e.target.value);
                }
              }}
            >
              <option value="">Open symbol in graph</option>
              {symbols.map((fn) => (
                <option key={fn.name} value={fn.name}>
                  {fn.name} · L{fn.line}
                </option>
              ))}
            </select>
          </>
        )}
        <a href={url} target="_blank" rel="noreferrer">
          GitHub <ArrowUpRight />
        </a>
      </div>
      {error ? (
        <div role="alert">
          {error} <button onClick={() => retry((i) => i + 1)}>Retry</button>
        </div>
      ) : lines.length ? (
        <pre tabIndex={0}>
          {lines.map((line, i) => (
            <div key={i}>
              <a
                className="ln"
                href={extracted ? url : url.slice(0, -1) + (i + 1)}
                target="_blank"
                rel="noreferrer"
              >
                {i + 1}
              </a>
              {line || " "}
            </div>
          ))}
        </pre>
      ) : (
        <p role="status">Reading file…</p>
      )}
    </dialog>
  );
}
