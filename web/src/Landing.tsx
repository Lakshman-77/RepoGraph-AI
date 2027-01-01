import { repositoryURL, errorMessage, recents, saveRecent } from "./experience";
import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Network,
  Search,
  Waypoints,
  LoaderCircle,
  GitFork,
  Braces,
  Workflow,
} from "lucide-react";
import { api, hosted, type Repo } from "./model";

export function Logo() {
  return (
    <div className="logo">
      <svg
        width="34"
        height="34"
        viewBox="0 0 36 36"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.4"
      >
        <path d="M6 24 17 6l13 18-12 7L6 24l13-5 11 5M17 6l2 13-1 12" />
        {[
          [6, 24],
          [17, 6],
          [30, 24],
          [19, 19],
          [18, 31],
        ].map(([x, y]) => (
          <circle key={x} cx={x} cy={y} r="3.6" fill="#0a171b" />
        ))}
      </svg>
      RepoGraph <b>AI</b>
    </div>
  );
}

function Orb() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current!,
      c = canvas.getContext("2d")!;
    canvas.width = canvas.height = 1440;
    c.scale(2, 2);
    c.translate(360, 360);
    let seed = 718;
    function rand() {
      seed = (seed * 16807) % 2147483647;
      return seed / 2147483647;
    }
    const points = Array.from({ length: 670 }, (_, i) => {
      const z = rand() * 2 - 1,
        t = rand() * Math.PI * 2,
        r = Math.sqrt(1 - z * z) * (i < 500 ? 1 : 0.6 + rand() * 0.38);
      return {
        x: r * Math.cos(t),
        y: r * Math.sin(t),
        z: z * (i < 500 ? 1 : 0.8),
        sz: rand(),
      };
    });
    const edges: number[][] = [];
    points.forEach((p, i) =>
      points.slice(0, i).forEach((q, j) => {
        if ((p.x - q.x) ** 2 + (p.y - q.y) ** 2 + (p.z - q.z) ** 2 < 0.046)
          edges.push([i, j]);
      }),
    );
    const dust = Array.from({ length: 2200 }, () => [
      rand() * 710 - 355,
      rand() * 710 - 355,
      rand(),
    ]);
    function draw(turn: number) {
      c.clearRect(-360, -360, 720, 720);
      const shade = c.createRadialGradient(-42, -68, 0, 0, 0, 345);
      ["#0f263cb0", "#092533b0", "#0b485c95", "#048f9c18", "#048f9c00"].forEach(
        (col, i) => shade.addColorStop([0, 0.48, 0.67, 0.72, 1][i], col),
      );
      c.fillStyle = shade;
      c.fillRect(-360, -360, 720, 720);
      for (const [x, y, s] of dust) {
        c.fillStyle = "rgba(140,214,255," + s * 0.48 + ")";
        c.fillRect(x, y, s * 1.4, s * 1.4);
      }
      const pts = points.map((p) => {
        const x = p.x * Math.cos(turn) + p.z * Math.sin(turn),
          z = p.z * Math.cos(turn) - p.x * Math.sin(turn);
        return {
          x: x * 235,
          y: p.y * 235,
          z,
          sz: p.sz,
          color:
            x + p.y * 0.75 < -0.45
              ? "103,244,210"
              : x + p.y * 0.8 > 0.6
                ? "134,129,255"
                : "70,191,254",
        };
      });
      for (const [a, b] of edges) {
        const p = pts[a],
          q = pts[b];
        c.beginPath();
        c.moveTo(p.x, p.y);
        c.lineTo(q.x, q.y);
        c.strokeStyle = "rgba(" + p.color + "," + (0.18 + 0.13 * p.z) + ")";
        c.lineWidth = 0.8;
        c.stroke();
      }
      for (let i = 0; i < 3; i++) {
        c.beginPath();
        c.ellipse(
          0,
          0,
          292 + i * 11,
          72 + i * 34,
          [-0.48, 0.68, -1.13][i],
          0,
          Math.PI * 2,
        );
        c.strokeStyle = ["#74f8de70", "#79aaff52", "#8174ff52"][i];
        c.stroke();
      }
      for (const p of pts) {
        const hot = p.sz > 0.936 && p.z > -0.38;
        if (hot) {
          const glow = c.createRadialGradient(p.x, p.y, 0, p.x, p.y, 21);
          glow.addColorStop(0, "rgba(" + p.color + ",.85)");
          glow.addColorStop(1, "rgba(" + p.color + ",0)");
          c.fillStyle = glow;
          c.fillRect(p.x - 21, p.y - 21, 42, 42);
        }
        c.beginPath();
        c.arc(p.x, p.y, hot ? 3.6 : 0.6 + p.sz * 1.65, 0, 7);
        c.fillStyle = hot
          ? "#dcfff8"
          : "rgba(" + p.color + "," + (0.59 + 0.4 * p.z) + ")";
        c.fill();
      }
    }
    draw(0.23);
    const move = (e: PointerEvent) => {
      if (
        e.pointerType === "mouse" &&
        !matchMedia("(prefers-reduced-motion: reduce)").matches
      )
        draw(0.23 + (e.clientX / innerWidth - 0.75) * 0.5);
    };
    canvas.addEventListener("pointermove", move);
    return () => canvas.removeEventListener("pointermove", move);
  }, []);
  return (
    <div className="orb" aria-hidden="true">
      <canvas ref={ref} />
      <span>
        <Braces />
        base64_decode
      </span>
      <span>
        <GitFork />
        want_bytes
      </span>
      <span>
        <Workflow />
        test_base64
      </span>
    </div>
  );
}

export function Landing({ open }: { open: (r: Repo) => void }) {
  const [recent, list] = useState(recents);
  const [url, setUrl] = useState(""),
    [busy, setBusy] = useState(""),
    [error, setError] = useState("");
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);
  async function load(demo: boolean, id?: string) {
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setBusy(
      id
        ? "Opening saved revision…"
        : demo
          ? "Opening the sample repository…"
          : hosted ? "Fetching public source and starting the browser analyzer…" : "Indexing source files and documentation…",
    );
    setError("");
    try {
      const result = await api<Repo>(
        id ? "workspace/" + id : demo ? "demo" : "workspace",
        demo || id ? undefined : { url: repositoryURL(url) },
        controller.signal,
      );
      if (!controller.signal.aborted) open(result);
    } catch (e) {
      if (!controller.signal.aborted) setError(errorMessage(e));
    } finally {
      if (request.current === controller) {
        request.current = null;
        setBusy("");
      }
    }
  }
  return (
    <div className="landing">
      <header>
        <Logo />
        <nav>
          <a href={hosted ? "https://github.com/Lakshman-77/RepoGraph-AI" : "/docs"} target="_blank" rel="noreferrer">
            <BookOpen />
            {hosted ? "GitHub" : "API docs"}
          </a>
          <button disabled={!!busy} onClick={() => load(true)}>
            Open demo <ArrowUpRight />
          </button>
        </nav>
      </header>
      <main>
        <div className="hero">
          <section>
            <div className="kicker">
              <i />
              GITHUB CODE EXPLORER
            </div>
            <h1>
              Understand your
              <br />
              <em>codebase.</em>
            </h1>
            <p>
              Find a feature, follow its callers and see what a change could affect. Start with a public GitHub repository.
            </p>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                load(false);
              }}
            >
              <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                <path d="M12 .7a11.5 11.5 0 0 0-3.64 22.41c.58.1.79-.25.79-.56v-2.21c-3.21.7-3.89-1.36-3.89-1.36-.52-1.34-1.27-1.69-1.27-1.69-1.04-.71.08-.7.08-.7 1.15.08 1.76 1.19 1.76 1.19 1.03 1.76 2.69 1.25 3.35.96.11-.75.4-1.25.73-1.54-2.56-.29-5.25-1.28-5.25-5.69 0-1.26.45-2.29 1.19-3.09-.12-.29-.51-1.46.11-3.05 0 0 .97-.31 3.16 1.18a11 11 0 0 1 5.76 0c2.2-1.49 3.16-1.18 3.16-1.18.63 1.59.23 2.76.12 3.05.74.8 1.18 1.83 1.18 3.09 0 4.42-2.69 5.39-5.26 5.68.41.36.78 1.06.78 2.14v3.22c0 .31.21.67.8.56A11.5 11.5 0 0 0 12 .7Z" />
              </svg>
              <input
                type="text"
                autoCapitalize="none"
                spellCheck={false}
                readOnly={!!busy}
                aria-invalid={!!error}
                aria-describedby="import-status"
                aria-label="Public GitHub repository URL"
                placeholder="GitHub URL or owner/repo"
                value={url}
                required
                onChange={(e) => {
                  setUrl(e.target.value);
                  setError("");
                }}
              />
              <button
                className="primary"
                aria-label={busy ? "Opening repository" : "Analyze"}
                disabled={!!busy}
              >
                {busy ? (
                  <LoaderCircle className="spin" />
                ) : (
                  <>
                    Analyze <ArrowRight />
                  </>
                )}
              </button>
            </form>
            <div className="sample">
              <span>{hosted ? "Python · Notebooks · README · CSV" : "Python · JavaScript · TypeScript"}</span>
              <button disabled={!!busy} onClick={() => load(true)}>
                Try pallets/itsdangerous <ArrowUpRight />
              </button>
            </div>
            {hosted && <p className="import-note">Public repositories up to 16 MiB compressed. The import service fetches the default branch. Questions stay in this tab.</p>}
            <div
              id="import-status"
              role="status"
              className={error ? "error" : "progress"}
            >
              {error || busy}
              {busy && (
                <button
                  className="plain"
                  onClick={() => {
                    request.current?.abort();
                    request.current = null;
                    setBusy("");
                  }}
                >
                  Stop waiting
                </button>
              )}
            </div>
          </section>
          <Orb />
        </div>
        {!hosted && !!recent.length && (
          <section className="recent">
            <div className="row between wrap">
              <strong>Recent repositories</strong>
              <button
                className="plain"
                title="Remove shortcuts from this browser. Indexed files stay in the local database."
                onClick={() => {
                  saveRecent();
                  list([]);
                }}
              >
                Clear shortcuts
              </button>
            </div>
            <div className="row wrap">
              {recent.map((r) => (
                <button
                  disabled={!!busy}
                  key={r.snapshot}
                  onClick={() => load(false, r.snapshot)}
                >
                  <GitFork />
                  {r.repository}
                  <small>{r.commit.slice(0, 7)}</small>
                  <ArrowUpRight />
                </button>
              ))}
            </div>
          </section>
        )}
        <div className="features">
          {[
            [
              Network,
              "Dependency graph",
              "Follow calls across files and modules.",
            ],
            [
              Search,
              hosted ? "Code search" : "Hybrid search",
              "Find code by name or behavior.",
            ],
            [Waypoints, "Change impact", "Find direct and indirect callers."],
          ].map(([Icon, title, copy]) => (
            <div key={String(title)}>
              <Icon />
              <div>
                <strong>{String(title)}</strong>
                <p>{String(copy)}</p>
              </div>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
