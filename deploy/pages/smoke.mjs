import { loadPyodide } from "pyodide";
import { readFile } from "node:fs/promises";
import assert from "node:assert/strict";

const runtime = await loadPyodide();
runtime.unpackArchive(new Uint8Array(await readFile("web/dist/engine.zip")), "zip");
const respond = runtime.runPython("from assistant import respond\nrespond");
const demo = JSON.parse(await readFile("web/dist/demo.json", "utf8"));
const files = JSON.parse(await readFile("web/dist/sources.json", "utf8"));
const target = "itsdangerous.serializer.Serializer.loads";
assert.ok(demo.graph.symbols.some(s => s.name === target));
for (const [query, pattern] of [
  ["What does this repository do?", /signed/i],
  ["What does Serializer.loads call?", /want_bytes/],
  ["How does Serializer.loads work?", /Serializer\.loads/],
  ["Where is signing implemented?", /signer\.py/],
]) {
  const output = JSON.parse(respond(JSON.stringify({query})));
  assert.match(output.answer, pattern);
  assert.ok(output.results.length);
  for (const hit of output.results) {
    assert.ok(hit.url.startsWith(`https://github.com/${demo.repository}/blob/${demo.commit}/`));
    assert.ok(files[hit.file][hit.first_line - 1] !== undefined);
  }
}
const results = JSON.parse(respond(JSON.stringify({query:"Serializer.loads", search:true})));
assert.equal(results.results[0].name, target);
console.log("Verified the demo graph, four source answers, citations and search in WebAssembly.");
