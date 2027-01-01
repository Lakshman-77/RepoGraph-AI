import test from "node:test";
import assert from "node:assert/strict";
import {
  repositoryURL,
  answerText,
  restore,
  remember,
  errorMessage,
} from "../src/experience.ts";
import { chat } from "../src/model.ts";

test("repository links and shortcuts resolve to the same GitHub root", () => {
  for (const value of [
    " psf/requests ",
    "github.com/psf/requests",
    "https://www.github.com/psf/requests.git/",
    "https://github.com/psf/requests?tab=readme#usage",
  ])
    assert.equal(repositoryURL(value), "https://github.com/psf/requests");
});
test("branch links, non-GitHub hosts and traversal are rejected", () => {
  for (const value of [
    "https://github.com/psf/requests/tree/main",
    "https://github.com.example.com/psf/requests",
    "org/..",
    "/bad",
    "",
    "git@github.com:org/project.git",
  ])
    assert.throws(() => repositoryURL(value));
});
test("errors distinguish moved repositories and large archives", () => {
  assert.match(errorMessage(Error("GitHub returned HTTP 301")), /moved/);
  assert.match(
    errorMessage(Error("GitHub response exceeds the download limit")),
    /smaller/,
  );
});
test("copy preserves citation order", () => {
  assert.equal(
    answerText("Where?", "Here [2] and there [1].", ["a", "b"]),
    "Where?\n\nHere [2] and there [1].\n\n[1] a\n[2] b",
  );
});
test("tab history is isolated by snapshot, clearable and resilient to storage errors", (t) => {
  const map = new Map();
  const storage = {
    setItem: (k, v) => map.set(k, v),
    removeItem: (k) => map.delete(k),
    getItem: (k) => map.get(k),
  };
  const original = Object.getOwnPropertyDescriptor(
    globalThis,
    "sessionStorage",
  );
  Object.defineProperty(globalThis, "sessionStorage", {
    configurable: true,
    value: storage,
  });
  t.after(() => {
    if (original) Object.defineProperty(globalThis, "sessionStorage", original);
    else delete globalThis.sessionStorage;
  });
  assert.equal(remember("chat:A", ["answer"]), true);
  assert.deepEqual(restore("chat:A"), ["answer"]);
  assert.equal(restore("chat:B"), null);
  remember("chat:A", null);
  assert.equal(restore("chat:A"), null);
  storage.setItem = () => {
    throw new Error("quota");
  };
  assert.equal(remember("chat:B", ["answer"]), false);
});
test("streaming shows preview before final answer across arbitrary network boundaries", async (t) => {
  const chunks = ['{"preview":[{"name":"ré', 'sumé"}]}\n{"answer":"yes"}\n'];
  const bytes = new TextEncoder().encode(chunks.join(""));
  const signal = new AbortController().signal;
  t.mock.method(globalThis, "fetch", async (url, options) => {
    assert.equal(options.signal, signal);
    return new Response(
      new ReadableStream({
        start(controller) {
          for (const b of bytes) controller.enqueue(Uint8Array.of(b));
          controller.close();
        },
      }),
    );
  });
  const events = [];
  const output = await chat({}, (hits) => events.push(hits[0].name), signal);
  assert.deepEqual([...events, output.answer], ["résumé", "yes"]);
});
test("interrupted chat streams never pass as completed answers", async (t) => {
  t.mock.method(
    globalThis,
    "fetch",
    async () => new Response('{"preview":[]}\n'),
  );
  await assert.rejects(
    chat({}, () => {}),
    /interrupted/,
  );
});

test(
  "stop releases a pending read even if the transport stays open",
  { timeout: 1500 },
  async (t) => {
    const ctrl = new AbortController();
    const response = new Response(
      new ReadableStream({
        start(controller) {
          controller.enqueue(new TextEncoder().encode('{"preview":[]}\n'));
        },
      }),
    );
    t.mock.method(globalThis, "fetch", async () => response);
    await assert.rejects(
      chat({}, () => ctrl.abort(), ctrl.signal),
      { name: "AbortError" },
    );
  },
);

import { recents, saveRecent } from "../src/experience.ts";
import { impact } from "../src/model.ts";
test("recent shortcuts are bounded, deduplicated and exclude code and chat", (t) => {
  const original = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
  let data = "";
  Object.defineProperty(globalThis, "localStorage", {
    configurable: true,
    value: {
      getItem: () => data,
      setItem: (_, v) => (data = v),
      removeItem: () => (data = ""),
    },
  });
  t.after(() => {
    if (original) Object.defineProperty(globalThis, "localStorage", original);
    else delete globalThis.localStorage;
  });
  for (const i of [1, 2, 3, 4, 5, 4])
    saveRecent({
      repository: "repo/" + i,
      commit: "a".repeat(40),
      snapshot: String(i).repeat(64),
      code: "private",
      query: "private",
    });
  assert.deepEqual(
    recents().map((r) => r.repository),
    ["repo/4", "repo/5", "repo/3", "repo/2"],
  );
  assert.ok(!data.includes("private"));
  saveRecent();
  assert.deepEqual(recents(), []);
});
test("class impact uses shortest external paths to constructor or methods", () => {
  const repo = {
    functions: [
      { name: "A" },
      { name: "A.f", owner: "A" },
      { name: "A.g", owner: "A" },
    ],
    calls: [
      ["A.f", "A.g"],
      ["direct", "A.f"],
      ["via", "direct"],
      ["make", "A"],
      ["make", "direct"],
    ].map(([caller, callee]) => ({ caller, callee, line: 1 })),
  };
  assert.deepEqual(
    impact(repo, "A").map((p) => [p[0].caller, p.length, p.at(-1).callee]),
    [
      ["make", 1, "A"],
      ["direct", 1, "A.f"],
      ["via", 2, "A.f"],
    ],
  );
});
