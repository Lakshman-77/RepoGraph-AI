// Keep both the interpreter and the user's questions in this browser.
importScripts("./pyodide.js");
async function start() {
  const [py, bundle] = await Promise.all([
    loadPyodide({indexURL: new URL("./", self.location.href).href}),
    fetch("./engine.zip").then(r => r.arrayBuffer()),
  ]);
  py.unpackArchive(bundle, "zip");
  return py.runPython("from assistant import respond\nrespond");
}
const ready = start();
self.onmessage = async ({data}) => {
  try {
    const ask = await ready;
    postMessage({id: data.id, result: JSON.parse(ask(JSON.stringify(data.body)))});
  } catch (error) {
    console.error(error);
    postMessage({id: data.id, error: "The browser analyzer couldn't complete this request. Refresh or try a shorter question."});
  }
};
