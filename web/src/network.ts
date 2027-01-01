import type { Edge, Repo } from "./model";
export type Direction = "both" | "in" | "out";
export function testFile(path: string) {
  return /(^|\/)(tests?[/_.]|spec\/)|(_test|\.test|\.spec)\./i.test(path);
}
export function neighborhood(
  repo: Repo,
  active: string,
  direction: Direction,
  depth: number,
  tests: boolean,
  limit = 24,
) {
  const allowed = new Set(
    repo.functions
      .filter((f) => tests || !testFile(f.file) || f.name === active)
      .map((f) => f.name),
  );
  const edges = repo.calls.filter(
    (e) => allowed.has(e.caller) && allowed.has(e.callee),
  );
  const names = new Set([active]);
  const shown = new Set<Edge>();
  // Walk upstream and downstream independently. A sibling caller is not a callee.
  const walks = (["in", "out"] as const)
    .filter((d) => direction === "both" || direction === d)
    .map((d) => ({
      from: d === "in" ? ("callee" as const) : ("caller" as const),
      to: d === "in" ? ("caller" as const) : ("callee" as const),
      seen: new Set([active]),
      front: new Set([active]),
    }));
  let clipped = false;
  for (let hop = 0; hop < depth; hop++) {
    for (const w of walks) {
      const next = new Set<string>();
      for (const edge of edges) {
        if (!w.front.has(edge[w.from])) continue;
        const target = edge[w.to];
        if (!names.has(target) && names.size >= limit) {
          clipped = true;
          continue;
        }
        names.add(target);
        shown.add(edge);
        if (!w.seen.has(target)) next.add(target);
        w.seen.add(target);
      }
      w.front = next;
    }
  }
  return { names, edges: [...shown], clipped };
}
export function hubs(repo: Repo) {
  const callers = new Map<string, Set<string>>();
  for (const { caller, callee } of repo.calls) {
    if (caller === callee) continue;
    if (!callers.has(callee)) callers.set(callee, new Set());
    callers.get(callee)!.add(caller);
  }
  return repo.functions
    .map((fn) => ({ fn, count: callers.get(fn.name)?.size ?? 0 }))
    .filter((x) => x.count)
    .sort((a, b) => b.count - a.count || a.fn.name.localeCompare(b.fn.name));
}

// Structural links are intentionally separate from callable paths and impact.
export function relationships(repo: Repo, active: string) {
  const selected = repo.functions.find((fn) => fn.name === active);
  const links: {
    from: string;
    to: string;
    label: string;
    file?: string;
    line?: number;
  }[] = [];
  for (const edge of repo.graph?.framework ?? []) {
    const { source: from, target: to, file, line } = edge;
    if ((from !== active && to !== active) || from === to) continue;
    const name =
      edge.route !== undefined ? "Possible " + edge.label : edge.label;
    links.push({
      from,
      to,
      file,
      line,
      label: from === active ? name + " →" : "← " + name,
    });
  }
  if (selected?.owner)
    links.push({ from: selected.owner, to: active, label: "Declared by" });
  for (const base of selected?.bases ?? [])
    links.push({ from: active, to: base, label: "Extends" });
  for (const node of repo.functions) {
    if (node.bases?.includes(active))
      links.push({ from: node.name, to: active, label: "Subclass" });
    if (node.owner === active)
      links.push({ from: active, to: node.name, label: "Method" });
  }
  return links;
}
