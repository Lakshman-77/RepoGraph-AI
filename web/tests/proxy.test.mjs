import test from "node:test";
import assert from "node:assert/strict";
import config from "../vite.config.js";

test("development proxy forwards streamed chat and indexed files but leaves UI assets local", () => {
  const routes = Object.keys(config.server.proxy).map((key) => new RegExp(key));
  const matches = (path) => routes.some((pattern) => pattern.test(path));
  for (const path of [
    "/chat?stream=true",
    "/source/abc?path=src%2Findex.py",
    "/workspace/abc",
    "/openapi.json",
    "/demo",
  ]) {
    assert.ok(matches(path), path);
  }
  for (const path of ["/src/main.tsx", "/index.html", "/source-map.js", "/"]) {
    assert.ok(!matches(path), path);
  }
});
