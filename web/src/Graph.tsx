import {
  relationships,
  neighborhood,
  testFile,
  type Direction,
} from "./network";
import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { graphlib, layout } from "@dagrejs/dagre";
import { Maximize, Minus, Plus, Scan } from "lucide-react";
import { type Repo, short } from "./model";

function diagram(
  repo: Repo,
  focus: string,
  direction: Direction,
  depth: number,
  tests: boolean,
  portrait: boolean,
) {
  const g = new graphlib.Graph().setGraph({
    rankdir: portrait ? "TB" : "LR",
    ranksep: 74,
    nodesep: 27,
    marginx: 25,
    marginy: 43,
  });
  const { names, edges, clipped } = neighborhood(
    repo,
    focus,
    direction,
    depth,
    tests,
  );
  const structural =
    direction === "both"
      ? relationships(repo, focus).filter(
          (r) =>
            tests ||
            !testFile(
              repo.functions.find(
                (f) => f.name === (r.from === focus ? r.to : r.from),
              )!.file,
            ),
        )
      : [];
  const displayed = structural.slice(
    0,
    Math.max(0, Math.min(portrait ? 4 : 7, 24 - names.size)),
  );
  for (const edge of displayed) {
    names.add(edge.from);
    names.add(edge.to);
    g.setEdge(edge.from, edge.to, { label: edge.label });
  }
  for (const n of names) g.setNode(n, { width: 178, height: 52 });
  for (const e of edges) g.setEdge(e.caller, e.callee, {});
  layout(g);
  return {
    clipped,
    more: structural.length - displayed.length,
    sites: edges.length,
    nodes: g.nodes().map((name) => ({ name, ...g.node(name) })),
    edges: g
      .edges()
      .map((e) => ({ ...e, label: g.edge(e).label, points: g.edge(e).points })),
    width: g.graph().width!,
    height: g.graph().height!,
  };
}
export function Graph({
  repo,
  active,
  pick,
  expand,
}: {
  repo: Repo;
  active: string;
  pick: (s: string) => void;
  expand?: () => void;
}) {
  const [direction, filter] = useState<Direction>("both"),
    [depth, level] = useState(1),
    [tests, include] = useState(true),
    [portrait, vertical] = useState(false);
  const area = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const observer = new ResizeObserver((entries) =>
      vertical(entries[0].contentRect.width < 520),
    );
    observer.observe(area.current!);
    return () => observer.disconnect();
  }, []);
  const model = useMemo(
    () => diagram(repo, active, direction, depth, tests, portrait),
    [repo, active, direction, depth, tests, portrait],
  );
  const [zoom, zoomTo] = useState(1),
    [pan, move] = useState({ x: 0, y: 0 });
  const drag = useRef<{ x: number; y: number } | null>(null);
  const reset = () => {
    move({ x: 0, y: 0 });
    zoomTo(1);
  };
  useLayoutEffect(reset, [model]);
  const { nodes, edges, width, height } = model;
  const scale = (z: number) => zoomTo(Math.min(4, Math.max(0.45, z)));
  return (
    <div className="graph">
      <div className="graphtop">
        <strong>Code graph</strong>
        <small>
          {nodes.length} {nodes.length === 1 ? "symbol" : "symbols"} ·{" "}
          {model.sites} {model.sites === 1 ? "call site" : "call sites"}
        </small>
        {expand && (
          <button onClick={expand} title="Explore graph">
            <Maximize />
          </button>
        )}
      </div>
      {!expand && (
        <div className="graph-options row wrap">
          <div className="segments" role="group" aria-label="Call direction">
            {(
              [
                ["both", "Both"],
                ["in", "Callers"],
                ["out", "Callees"],
              ] as const
            ).map(([value, label]) => (
              <button
                key={value}
                aria-pressed={direction === value}
                onClick={() => filter(value)}
              >
                {label}
              </button>
            ))}
          </div>
          <select
            aria-label="Graph depth"
            value={depth}
            onChange={(e) => level(Number(e.target.value))}
          >
            {[1, 2, 3].map((x) => (
              <option key={x} value={x}>
                {x === 1 ? "Direct only" : x + " hops"}
              </option>
            ))}
          </select>
          <label>
            <input
              type="checkbox"
              checked={tests}
              onChange={(e) => include(e.target.checked)}
            />{" "}
            Include tests
          </label>
        </div>
      )}
      <div
        ref={area}
        className="plane"
        onPointerDown={(e) => {
          if ((e.target as Element).closest("[role=button]")) return;
          drag.current = { x: e.clientX - pan.x, y: e.clientY - pan.y };
          e.currentTarget.setPointerCapture(e.pointerId);
        }}
        onPointerMove={(e) => {
          if (drag.current)
            move({
              x: e.clientX - drag.current.x,
              y: e.clientY - drag.current.y,
            });
        }}
        onPointerUp={() => (drag.current = null)}
        onPointerCancel={() => (drag.current = null)}
      >
        {(model.clipped || !edges.length) && (
          <small className="map-note">
            {model.clipped
              ? "Showing 24 symbols. Narrow the direction or depth."
              : "No matching calls for this selection."}
          </small>
        )}
        <svg
          className="map"
          aria-label="Call, class and framework graph"
          style={{
            transform:
              "translate(" + pan.x + "px," + pan.y + "px) scale(" + zoom + ")",
          }}
          viewBox={
            "0 0 " +
            width +
            " " +
            Math.max(nodes.length === 1 ? 290 : 180, height)
          }
        >
          <defs>
            {["#42546d", "#55dfc6"].map((color, i) => (
              <marker
                key={color}
                id={"arrow" + i}
                markerWidth="7"
                markerHeight="7"
                orient="auto"
                refX="6"
                refY="3.5"
              >
                <path d="M0 0L7 3.5L0 7Z" fill={color} />
              </marker>
            ))}
          </defs>
          {edges.map(({ v, w, points, label }) => {
            const connected = v === active || w === active;
            const a = points[0],
              b = points.at(-1)!,
              mid = (a.x + b.x) / 2;
            const d =
              points.length > 3 || portrait
                ? "M" +
                  points
                    .map((p: { x: number; y: number }) => p.x + "," + p.y)
                    .join(" L")
                : `M${a.x},${a.y} C${mid},${a.y} ${mid},${b.y} ${b.x},${b.y}`;
            return (
              <path
                key={v + "-" + w}
                d={d}
                fill="none"
                strokeDasharray={label ? "6 4" : undefined}
                stroke={label ? "#eca85a" : connected ? "#55dfc6" : "#42546d"}
                strokeWidth="1.6"
                markerEnd={
                  label ? undefined : "url(#arrow" + Number(connected) + ")"
                }
              >
                <title>{label ?? "Calls"}</title>
              </path>
            );
          })}
          {nodes.map((n) => {
            const f = repo.functions.find((f) => f.name === n.name)!,
              isActive = n.name === active,
              test = testFile(f.file);
            const color = isActive
              ? "#65f4ca"
              : f.kind === "class"
                ? "#ffc782"
                : f.kind === "method"
                  ? "#c4acff"
                  : test
                    ? "#d7bafe"
                    : "#84baff";
            return (
              <g
                key={n.name}
                role="button"
                tabIndex={0}
                aria-pressed={isActive}
                aria-label={n.name}
                transform={`translate(${n.x - 89} ${n.y - 26})`}
                onClick={() => pick(n.name)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    pick(n.name);
                  }
                }}
              >
                <title>{n.name}</title>
                <rect
                  width="178"
                  height="52"
                  rx="9"
                  fill={isActive ? "#11372f" : "#141f30"}
                  stroke={isActive ? color : "#394961"}
                  strokeWidth="1.4"
                />
                <circle cx="15" cy="18" r="4" fill={color} />
                <text x="26" y="22" fill={color}>
                  {short(n.name).length > 18
                    ? short(n.name).slice(0, 17) + "…"
                    : short(n.name)}
                </text>
                <text x="26" y="39" fill="#a3b1c5" fontSize="10">
                  {f.kind === "method"
                    ? "M · " + short(f.owner!).slice(0, 18)
                    : f.kind === "class"
                      ? "Class · " + f.file.split("/").at(-1)!.slice(0, 14)
                      : f.file.split("/").at(-1)!.slice(0, 22)}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
      {model.more > 0 && (
        <small className="more-links">
          {model.more} more links in the relationship list
        </small>
      )}
      <div className="graphbar">
        <div className="legend">
          <i />
          Selected <i />
          Function <i />
          Method <i style={{ background: "#ffc782" }} /> Class
        </div>
        <div className="controls">
          <button title="Zoom out" onClick={() => scale(zoom / 1.25)}>
            <Minus />
          </button>
          <span>{Math.round(zoom * 100)}%</span>
          <button title="Zoom in" onClick={() => scale(zoom * 1.25)}>
            <Plus />
          </button>
          <button title="Fit graph" onClick={reset}>
            <Scan />
          </button>
        </div>
      </div>
    </div>
  );
}
