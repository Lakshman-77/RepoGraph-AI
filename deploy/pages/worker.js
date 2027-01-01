importScripts("./pyodide.js");

async function start() {
  const [py, bundle] = await Promise.all([
    loadPyodide({indexURL: new URL("./", self.location.href).href}),
    fetch("./engine.zip").then(r => r.arrayBuffer()),
  ]);
  // Only the application package is unpacked. Public repositories stay in memory.
  py.unpackArchive(bundle, "zip");
  py.runPython("from assistant import respond, import_public");
  return py;
}

const ready = start();
self.onmessage = async ({data: {id, body}}) => {
  try {
    const py = await ready;
    if (body.archive) {
      const load = py.globals.get("import_public");
      try {
        const {repo, error} = JSON.parse(load(body.name, new Uint8Array(body.archive)));
        postMessage({id, result: repo, error});
      } finally { load.destroy(); }
    } else {
      const ask = py.globals.get("respond");
      try { postMessage({id, result: JSON.parse(ask(JSON.stringify(body)))}); }
      finally { ask.destroy(); }
    }
  } catch (error) {
    console.error(error);
    postMessage({id, error: body.archive ? "Could not index this repository. Try a smaller Python project." : "Unable to analyze that question. Try a shorter question or a specific symbol."});
  }
};
