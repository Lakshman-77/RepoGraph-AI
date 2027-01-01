import { useState } from "react";
import unseen from "../../evaluation/unseen-results.json";
import firstRun from "../../evaluation/unseen-first.json";
import baseline from "../../evaluation/quality-baseline.json";
import original from "../../evaluation/quality-results.json";

const groups = {
  generated: "Explanations",
  graph: "Graph answers",
  framework: "Frameworks",
  clarify: "Clarification",
  abstain: "Abstention",
};
const previous = [...baseline.runs, ...firstRun.runs].filter(
  (r) => r.group === "generated",
);
function earlier(query: string, attempt: number) {
  return previous.find((r) => r.query === query && r.attempt === attempt);
}

export function Quality() {
  const [fresh, setFresh] = useState(false);
  return (
    <section className="panel quality">
      <div className="row between wrap">
        <h3>Answer quality</h3>
        <div className="segments" role="group" aria-label="Benchmark dataset">
          <button
            aria-pressed={!fresh}
            className={!fresh ? "selected" : ""}
            onClick={() => setFresh(false)}
          >
            Original set
          </button>
          <button
            aria-pressed={fresh}
            className={fresh ? "selected" : ""}
            onClick={() => setFresh(true)}
          >
            New repositories
          </button>
        </div>
      </div>
      {fresh ? (
        <p>
          The first run passed {firstRun.runs.filter((r) => r.passed).length} of{" "}
          {firstRun.runs.length} attempts. These results show a retest after
          reviewing the misses. Expand an answer to compare both runs.
        </p>
      ) : (
        <p>
          On v0.11.0,{" "}
          {
            baseline.runs.filter((r) => r.group === "generated" && r.passed)
              .length
          }{" "}
          of {baseline.runs.filter((r) => r.group === "generated").length}{" "}
          explanations passed. Expand an answer to compare versions.
        </p>
      )}
      <QualityReport key={String(fresh)} report={fresh ? unseen : original} />
    </section>
  );
}

function QualityReport({ report }: { report: typeof original }) {
  const generated = report.runs.filter((r) => r.group === "generated");
  const consistent = [...new Set(generated.map((r) => r.query))].filter((q) =>
    generated.filter((r) => r.query === q).every((r) => r.passed),
  ).length;
  const facts = generated.flatMap((r) => r.checks);
  const total = (field: "valid" | "invalid") =>
    generated.reduce((s, r) => s + r[field], 0);

  const [group, select] = useState("generated");
  const [misses, toggle] = useState(generated.some((r) => !r.passed));
  const runs = report.runs.filter(
    (r) => r.group === group && (!misses || !r.passed),
  );
  return (
    <>
      <div className="row between wrap">
        <small>
          {report.model} · {new Set(report.runs.map((r) => r.repository)).size}{" "}
          pinned repositories
        </small>
      </div>
      <p>
        {generated.length / report.repeats} explanation questions, each asked{" "}
        {report.repeats} times. A pass requires every expected detail with a
        matching inline citation, the intended answer mode and no flagged
        contradictions. These automated checks can miss errors.
      </p>
      <div className="quality-groups">
        {Object.entries(groups).map(([id, title]) => {
          const sample = report.runs.filter((r) => r.group === id);
          if (!sample.length) return null;
          return (
            <button
              key={id}
              aria-pressed={group === id}
              onClick={() => {
                select(id);
                toggle(sample.some((r) => !r.passed));
              }}
            >
              {title}
              <strong>
                {sample.filter((r) => r.passed).length} / {sample.length}
              </strong>
            </button>
          );
        })}
      </div>
      {group === "generated" && (
        <p>
          {consistent} of {generated.length / report.repeats} questions passed
          every run · {facts.filter((c) => c.supported).length} of{" "}
          {facts.length} expected details matched with evidence ·{" "}
          {total("valid")} valid cited ranges · {total("invalid")} invalid
        </p>
      )}
      <label>
        <input
          type="checkbox"
          checked={misses}
          onChange={(e) => toggle(e.target.checked)}
        />{" "}
        Show only failed checks
      </label>
      <div className="quality-list">
        {!runs.length && <p>No failures in this group.</p>}
        {runs.map((r) => (
          <details key={r.query + r.attempt}>
            <summary>
              <span className={r.passed ? "ok" : "miss"}>
                {r.passed ? "Pass" : "Miss"}
              </span>{" "}
              {r.query}{" "}
              <small>
                {r.repository} · Run {r.attempt}
              </small>
            </summary>
            <p>
              {r.strategy} · {r.seconds.toFixed(2)} s · {r.commit.slice(0, 8)}
            </p>
            <blockquote>{r.answer}</blockquote>
            {earlier(r.query, r.attempt) && (
              <details className="prior-answer">
                <summary>
                  {report === original ? "v0.11.0" : "First run"} ·{" "}
                  {earlier(r.query, r.attempt)?.passed ? "Pass" : "Miss"}
                </summary>
                <blockquote>{earlier(r.query, r.attempt)?.answer}</blockquote>
                {earlier(r.query, r.attempt)?.citations.map((url, i) => (
                  <a key={i} href={url} target="_blank" rel="noreferrer">
                    Earlier source [{i + 1}] ↗{" "}
                  </a>
                ))}
              </details>
            )}
            {!r.modeOK && <p>Unexpected response mode</p>}
            {r.forbidden && <p>Flagged a possible contradiction</p>}
            {r.invalid > 0 && <p>Invalid source reference</p>}
            {r.checks.map((c) => (
              <div key={c.pattern}>
                <span className={c.supported ? "ok" : "miss"}>
                  {c.supported
                    ? "Matched"
                    : c.matched
                      ? "Missing evidence"
                      : "Missing phrase"}
                </span>{" "}
                <code>{c.pattern}</code> ·{" "}
                <a
                  target="_blank"
                  rel="noreferrer"
                  href={
                    "https://github.com/" +
                    r.repository +
                    "/blob/" +
                    r.commit +
                    "/" +
                    c.file +
                    "#L" +
                    c.line
                  }
                >
                  {c.file} L{c.line} ↗
                </a>
              </div>
            ))}
            <div className="row wrap">
              {r.citations.map((url, i) => (
                <a key={i} href={url} target="_blank" rel="noreferrer">
                  Source [{i + 1}] ↗
                </a>
              ))}
            </div>
          </details>
        ))}
      </div>
    </>
  );
}
