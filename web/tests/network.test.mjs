import { test } from "node:test";
import assert from "node:assert/strict";
import { neighborhood, hubs, relationships } from "../src/network.ts";

const repo = {
  functions: ["a", "b", "c", "d", "t"].map((name) => ({
    name,
    file: name === "t" ? "tests/unit.py" : "library.py",
  })),
  calls: [
    ["t", "a"],
    ["a", "b"],
    ["a", "b"],
    ["b", "c"],
    ["d", "c"],
  ].map(([caller, callee], line) => ({ caller, callee, line })),
};
test("walks follow the chosen direction and retain separate call lines", () => {
  assert.deepEqual(
    [...neighborhood(repo, "b", "in", 1, true).names],
    ["b", "a"],
  );
  assert.deepEqual(
    [...neighborhood(repo, "b", "out", 2, true).names],
    ["b", "c"],
  );
  const view = neighborhood(repo, "b", "both", 2, true);
  assert.deepEqual([...view.names], ["b", "a", "c", "t"]);
  assert.equal(view.edges.length, 4);
});
test("test filter keeps selected node and reports truncation", () => {
  assert.deepEqual(
    [...neighborhood(repo, "b", "in", 2, false).names],
    ["b", "a"],
  );
  assert.ok(neighborhood(repo, "t", "out", 1, false).names.has("t"));
  assert.equal(neighborhood(repo, "b", "both", 2, true, 2).clipped, true);
});
test("cycles terminate and duplicate calls do not inflate popularity", () => {
  const cyclic = {
    ...repo,
    calls: [...repo.calls, { caller: "c", callee: "b", line: 8 }],
  };
  assert.equal(neighborhood(cyclic, "b", "out", 3, true).edges.length, 2);
  assert.equal(hubs(repo)[0].fn.name, "c");
  assert.equal(hubs(repo).find((item) => item.fn.name === "b").count, 1);
});
test("class ownership and inheritance stay separate from executable edges", () => {
  const repo = {
    functions: [
      { name: "A", kind: "class", file: "a.py" },
      { name: "A.run", owner: "A", kind: "method", file: "a.py" },
      { name: "B", bases: ["A"], kind: "class", file: "b.py" },
    ],
    calls: [],
  };
  assert.deepEqual(
    relationships(repo, "A").map((r) => r.label),
    ["Method", "Subclass"],
  );
  assert.equal(relationships(repo, "A.run")[0].from, "A");
  assert.equal(relationships(repo, "B")[0].label, "Extends");
  assert.equal(neighborhood(repo, "A", "both", 3, true).edges.length, 0);
  assert.equal(hubs(repo).length, 0);
});

test("HTTP candidates are directional and separate from direct calls", () => {
  const graph = {
    framework: [
      {
        source: "a",
        target: "d",
        label: "GET /users",
        route: 0,
        file: "ui.ts",
        line: 7,
      },
    ],
  };
  const sample = { ...repo, graph };
  assert.equal(relationships(sample, "d")[0].label, "← Possible GET /users");
  assert.equal(relationships(sample, "a")[0].line, 7);
  assert.equal(relationships(sample, "b").length, 0);
  assert.deepEqual(
    neighborhood(sample, "a", "out", 1, true),
    neighborhood(repo, "a", "out", 1, true),
  );
});
