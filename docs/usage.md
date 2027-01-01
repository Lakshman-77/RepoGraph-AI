# Local setup and API guide

## Run the React workspace

Use Python 3.12 and Node.js 24. From the project root, install dependencies, build the frontend and start the local PostgreSQL demo in terminal one.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-search.txt
npm ci --prefix demo
npm ci --prefix web
npm run build --prefix web
npm run db --prefix demo
```

In a second terminal at the project root, start the API and UI together.

```sh
.venv/bin/python -m uvicorn repograph.api:app --host 127.0.0.1 --port 8774
```

Open [RepoGraph AI](http://127.0.0.1:8774/) and choose **Open demo**. The first run fetches the pinned sample and the embedding model. Subsequent visits reuse the local index. For development, run `npm run dev --prefix web` alongside the API. The Vite proxy targets port 8774.

1. In **Knowledge graph**, select **want_bytes** and click **Analyze impact** to trace direct and indirect callers, including methods.
2. In **Source assistant**, ask “What calls want_bytes?” and follow a numbered citation.
3. In **Knowledge graph**, filter by symbol type, select a node and zoom or drag the graph. Each view shows a connected neighborhood of up to 24 symbols. The impact report uses the full indexed graph.
4. [Evaluation](http://127.0.0.1:8774/#evaluation) opens with answer quality. Scroll to **Retrieval benchmark** to compare three strategies on 36 questions across three pinned projects. Filter by repository, question type or first-result misses. See the [methodology and results](../evaluation/README.md).

The main form accepts small public repositories, including notebook and dataset projects. POST /workspace indexes one commit and returns its graph and function bodies together. New sessions start on the landing page. The sample is available directly at [the demo URL](http://127.0.0.1:8774/#demo).

## How a reasoning question is answered

The assistant keeps direct answers for recognized inventory and source facts. For eligible behavioral questions it identifies symbols and requested details such as comparisons, conditions, ordering, exceptions and return values. It ranks code, resolves neighboring calls and looks for related tests and documentation. The execution pass parses selected files without running them. It extracts conditional statements, calls, exceptions and returns. Context is bounded to three implementation files for syntax analysis and seven evidence windows for planned generation. Some exact questions bypass generation.

The final check examines each generated sentence against the passages it cites. It screens identifiers, quantities, some ordering claims, mode qualifiers, method names and examples. A valid link does not prove the claim. These are conservative rules and may remove a correct inference or leave an unsupported interpretation. Check the source before acting on an answer. Generated text is not a runtime trace. Aliases, nested callbacks, generated code and indirect calls can be missed.

## Document coverage

Reimport a repository after upgrading. Open Overview to check paths and warnings. The assistant reads the saved revision. It never runs a notebook or retrains a model.

- Notebook references use one-based positions including Markdown cells. Source is capped at 12,000 characters per cell. Selected stream outputs such as accuracy, best parameters and feature rankings can appear separately. Rich displays, images and arbitrary logs are skipped. A saved output may be stale or belong to a different split. Check the cell before comparing scores.
- CSV and TSV summaries count nonempty records after an assumed header. The reader retains up to 60 filtered column names and no subsequent records. Headerless data, unusual delimiters and inconsistent widths can affect interpretation. Row-level statistical questions require other evidence.
- Search dependencies include pypdf. The PDF worker reads embedded text on the first 80 pages, up to 8,000 characters per page. No OCR is performed. Tables, column order and page breaks can disrupt the text. The worker has a five-second timeout and additional Linux CPU and address-space limits.
- These formats share a budget of 200 documents, 16 MiB uncompressed, 6 MiB per file and 1.8 million extracted characters. Archive and source limits still apply. Hidden and vendor paths are excluded from the visible inventory. An indexed path can contain partial evidence.
- The source reader shows extracted text for documents. GitHub links open the pinned file. Use the displayed cell or page to locate the passage. Document text is available to chat, while call graphs and function embeddings retain their language-specific coverage.

For a trace, try `Trace Class.method` with a symbol from the graph. The assistant follows resolved calls up to three edges deep, visiting at most eight symbols and showing up to twelve source windows. Additional calls such as reads and writes may be shown by their spelling. Only explicit graph edges establish a resolved target. The displayed sequence is a static traversal. Aliases, default function parameters, callbacks and runtime dispatch may conceal important steps.

Reimport existing snapshots to enable year ranges for CSV and TSV files with one Year header and consistent four-digit nonempty values. The maximum observed year does not establish completeness.

Direct answers use recognized question patterns. Generated sentences undergo citation and literal checks. A cited number can still be attributed to the wrong experiment. Verify the evidence before relying on an answer.

## Language coverage

- Python uses the built-in AST. Workspace calls through a context manager can resolve when a local class explicitly returns itself from its entry method.
- JavaScript and TypeScript use [Tree-sitter](../repograph/ecma.py) in the archive worker. The parser accepts JS, JSX, TS, TSX, MJS, CJS, MTS and CTS. It maps top-level functions, arrow functions, classes and methods. It follows direct calls through simple relative imports, named aliases, default exports, namespace imports, common CommonJS assignments, local instances, this and super.
- JSX render links and direct event attributes can resolve imported, local or inline handlers. Use the graph view to explore these relationships. Higher-order components, prop forwarding, package aliases and computed properties may have no links.
- The route list covers module-level Flask and FastAPI app decorators and Express apps with named or inline handlers, including directly mounted local or imported routers. Ask `List API routes` or `Who handles POST /items?`. Nested mounts, blueprints, middleware order, generated paths, redirects, custom converters and deployment rewrites are outside this analysis.
- Literal root-relative fetch and Axios method calls can link to one matching route by verb and path. Simple path parameters are supported. Zero or multiple candidates produce no HTTP edge. Dynamic URLs, external URLs and unknown fetch options are skipped. A static match may point to an unrelated server in the same archive. Type declarations and files with syntax errors remain text only. Code previews and web function indexing cover the first 80 lines per symbol.
- The archive budget for non-Python source and documentation is 500 files and 5 MiB combined. The assistant stores up to 30,000 text sections. Check indexing warnings when coverage is partial.
- Ask `Trace from A to B` with qualified Python names to see a shortest static path. Each reported call links to its source line. Large results show the first 16 hops. Runtime behavior depends on branches and dispatch.
- New analyses use graph version 4. Analyze old repository URLs again to pick up the new edges. Reopening a saved snapshot uses its existing index.

## Try the CLI in a minute

From the repository root with Python 3.9 or newer, run

```sh
python3 -m repograph examples/checkout pricing.calculate_tax --html
```

Open `report.html` in your browser. Expand the path beginning with `api.create_order`. The checkout endpoint never mentions tax, but you can follow three calls to reach it.

```mermaid
flowchart LR
    A[api.create_order] --> B[orders.checkout]
    C[api.preview_cart] --> D[orders.estimate]
    B --> E[pricing.order_total]
    D --> E
    E --> F[pricing.calculate_tax]
    G[accounting.tax_report] --> H[accounting.list_of_taxes]
    H --> F
```

The fixture has **2 direct and 5 indirect callers** across 4 files, including the file containing the tax calculation. Choose `pricing.order_total` instead. The accounting branch disappears because it calls the tax function independently.

## Analyze a local project

Use the directory from which absolute imports resolve. Omit the symbol to list available names.

```sh
python3 -m repograph examples/checkout
python3 -m repograph examples/checkout orders.checkout
python3 -m unittest discover -s tests -p test_graph.py -v
```

Use small, trusted local projects. The parser reads files without importing them. It has no resource isolation. The optional report embeds indexed function bodies and replaces a previous generated report in the working directory. Keep private reports local.

## Analyze a public GitHub repository

Use Python 3.12 for the API. From the project root, create the environment once.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
```

Run all tests offline and start the local server.

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m uvicorn repograph.api:app --host 127.0.0.1 --port 8774
```

Open [Swagger UI](http://127.0.0.1:8774/docs), expand **POST /analyze**, click **Try it out**, then **Execute**. Alternatively, run this in a second terminal.

```sh
curl -sS http://127.0.0.1:8774/analyze \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://github.com/pallets/itsdangerous"}' | python3 -m json.tool
```

[The endpoint](../repograph/api.py) resolves HEAD to a commit, downloads that exact ZIP and runs [a separate parser process](../repograph/snapshot.py) without unpacking files to disk. Results include the commit, statistics, warnings, functions and calls. Each call links to the caller's source line. The original function and call counts include tests and exclude methods. The separate `graph` field includes classes, methods, ownership, resolved bases and call sites. Classes are counted at module scope. Unresolved calls do not count. No database or token is required. Each request downloads a fresh snapshot.

For example, at [672971d](https://github.com/pallets/itsdangerous/tree/672971d66a2ef9f85151e53283113f33d642dabd), the analyzer indexed 15 Python files, 26 classes, 15 unique functions and 11 resolved call sites. Inspect [the call from base64_decode to want_bytes](https://github.com/pallets/itsdangerous/blob/672971d66a2ef9f85151e53283113f33d642dabd/src/itsdangerous/encoding.py#L32). The default branch may change.

This prototype is for local use. Limits per request are 10 MiB downloaded, 10,000 ZIP entries, 500 eligible Python files, 512 KiB per file, 5 MiB combined source and 15 seconds of worker time. The server allows two analyses at once per process. GitHub may rate limit anonymous requests. The worker has no OS memory cap. Add isolation, authentication and request quotas before public deployment.

## Semantic search

The optional search API uses Python 3.12, Sentence Transformers and PostgreSQL with pgvector. For a self-contained demo, install Node.js 24 and start PGlite from the project root in one terminal. Its local database is stored in `.pgdata/demo`. The demo listener has no authentication and should only run on a trusted machine.

```sh
npm ci --prefix demo
npm run db --prefix demo
```

Alternatively set `REPOGRAPH_DATABASE_URL` to your PostgreSQL connection string. The database must have pgvector available and the role must be able to create the table and enable the extension if needed.

In another terminal, use the virtual environment above and start one API instance.

```sh
.venv/bin/python -m pip install -r requirements-search.txt
.venv/bin/python -m uvicorn repograph.api:app --port 8774
```

1. In [Swagger UI](http://127.0.0.1:8774/docs), run **POST /index** with the example repository. The first call downloads the pinned MiniLM model from Hugging Face unless already cached. Embedding runs on CPU.
2. Copy the response's `snapshot` into **POST /search**. Try the following request with your ID.

```json
{
  "snapshot": "0c1c75402ea78808490bd0a74d8d9cc446e3655668dc9dac00b6e21f768998a9",
  "query": "Where is data encoded and decoded?",
  "limit": 5
}
```

3. Follow each result's URL to the corresponding commit and lines. Scores are cosine similarities. They are not confidence probabilities.

[Search implementation](../repograph/search.py) indexes functions, methods and class previews, splitting long definitions into 192-token windows with 32 tokens of overlap. Each window includes the symbol name in its embedding input. The service stores code snippets and 384-dimensional vectors locally until the database is cleared. It limits each index to 1,000 chunks. Re-indexing the same snapshot replaces its rows in one transaction. A different commit produces a different snapshot. Search uses cosine similarity within one snapshot. Hybrid ranking also considers symbol names and graph context. Use `/ask` for graph expansion and cited answers.

### Measure the baseline

```sh
.venv/bin/python evaluation/baseline.py
```

The [recorded run](../evaluation/vector-results.json) used 16 chunks at commit `672971d`. Two of five queries returned a labeled function first. Mean Recall@5 was 1.00. Median local search latency was 8.63 ms after indexing, including HTTP and excluding ingestion. The five questions were selected after exploratory searches, so this is a regression check on one small repository. A larger held-out evaluation is needed before generalizing. Compare commit IDs when rerunning because the script follows HEAD.

One useful failure is that “Convert an integer to bytes” ranks `bytes_to_int` before `int_to_bytes`. The two functions share vocabulary. Future ranking experiments should check whether they preserve the direction of conversion.

## Automatic retrieval

After indexing the sample, open the [explorer](http://127.0.0.1:8774/explore) and leave **Auto route** selected. The example buttons run live queries. **POST /route** needs only the snapshot ID and question.

```json
{
  "snapshot": "0c1c75402ea78808490bd0a74d8d9cc446e3655668dc9dac00b6e21f768998a9",
  "query": "What could break if I change encoding?"
}
```

| Example question | Strategy | Evidence |
| --- | --- | --- |
| Where is base64_decode defined? | Symbol | First chunk of the definition |
| How does encoding work? | Semantic | Ranked snippets and source links |
| What calls base64_decode? | Graph | Reverse call paths |
| What does base64_decode call? | Graph | Forward call paths |
| What could break if I change encoding? | Hybrid | External callers of functions in the encoding module, ranked by distance and similarity |

[The router](../repograph/router.py) uses English patterns and the indexed symbol catalog. Each response reports the strategy and tools used. Graph-only and symbol requests skip the embedding model. Ambiguous matches return choices. Resubmit the same question with a qualified `target` to select a function. Unknown explicit identifiers can return `unresolved`. For a descriptive dependency question without an exact match, verify the inferred target before relying on its paths.

This is deterministic routing. It does not use a language model to plan tool calls. Unfamiliar phrasing, common words that are also function names and questions about multiple functions can need clarification or a manual direction. Semantic results are code excerpts. The optional local model highlights a function call path only when one is available.

### Routing evaluation

Run `.venv/bin/python evaluation/routing.py` after indexing the sample revision `672971d`. The [recorded run](../evaluation/routing-results.json) compares identical question payloads at /search and /route without supplying a target or direction. All 13 development questions selected the expected strategy and direction. Retrieval quality is measured separately against labeled functions.

| Method | Top-1 hit rate | Mean Recall@5 | Median HTTP latency |
| --- | ---: | ---: | ---: |
| Vector | 15.38% | 84.87% | 7.86 ms |
| Automatic | 76.92% | 98.72% | 8.43 ms |

The sample contains five concept lookups, five dependency or impact questions, two definition queries and one module impact query. These questions guided development. Results describe this warmed local run on one small repository, with generation disabled. They do not estimate accuracy on unseen projects.

## Ask about impact

Start the database and API above. Run **POST /index** once for `pallets/itsdangerous` or expand the repository selector in the [call explorer](http://127.0.0.1:8774/explore) and click **Index repository**. Snapshots created before graph indexing require a fresh index. The explorer starts with the sample ID for commit `672971d`. After selecting another repository, enter a function name from it.

Try **Ask RepoGraph** with the example question. Moving from one hop to two reveals `test_base64_bad → base64_decode → want_bytes`. The same query is available through **POST /ask**.

```json
{
  "snapshot": "0c1c75402ea78808490bd0a74d8d9cc446e3655668dc9dac00b6e21f768998a9",
  "query": "What could be affected if I change want_bytes?",
  "direction": "callers",
  "depth": 2,
  "limit": 10,
  "generate": false
}
```

[Graph retrieval](../repograph/graph.py) starts from an optional fully qualified `target`, a unique symbol mentioned in the question, or the closest semantic match. Confirm the selected target before relying on a path. Choose `callers` for potential impact, `callees` for downstream calls or `both` for an overview with semantic matches. The manual /ask endpoint accepts an explicit direction. Traversal retains one shortest path per symbol up to four hops. Direct neighbors rank before indirect ones, with semantic similarity breaking ties. The snippet is the best matching chunk of the related function. The path links point to exact call sites.

The graph and chunks are written together in a single PostgreSQL transaction. Edges cover resolved function calls, including calls through imports. The React workspace also stores a typed code graph. Dashed links indicate ownership or inheritance and do not count as calls. The parser recognizes common receivers such as self, cls, simple constructor assignments, annotated parameters and zero-argument super() in single inheritance. Dynamic dispatch and multiple inheritance can leave gaps. The lightweight explorer at /explore remains available alongside the React workspace.

Answers are rendered from static evidence. Optional `generate: true` loads SmolLM2-360M-Instruct locally (about 724 MB on first use). [The model](../repograph/answer.py) selects from up to eight supported paths using next-token scores. Code supplies the statement and links. This restricts generation to known paths after an unconstrained model invented a hypothetical implementation change in testing. It cannot explain arbitrary behavior or predict whether a change will cause a failure.

### Compare retrieval strategies

Run `.venv/bin/python evaluation/compare.py` against the running API. The script checks the sample revision before scoring. [Recorded results](../evaluation/comparison.json) use five lookup and five dependency questions with the same query text, snapshot and result limit for both systems. The graph strategy receives the traversal direction and resolves exact symbols. The comparison measures the combined strategy, and does not isolate the effect of graph traversal alone. Timing excludes model generation and indexing.

| Question group | Vector Recall@5 | Graph Recall@5 | Vector median | Graph median |
| --- | ---: | ---: | ---: | ---: |
| Lookup | 100% | 100% | 8.88 ms | 10.55 ms |
| Dependency | 76.67% | 96.67% | 9.20 ms | 11.15 ms |

One impact question has six labeled callers, so five results can recover at most five of them. These are development checks on one small repository. A held-out evaluation across multiple projects is still needed.

## How the trace works

1. [The indexer](../repograph/index.py) uses Python's abstract syntax tree to identify module-level functions and collect calls with source locations. Resolution happens after scanning all files so file order doesn't matter.
2. A call from A to B creates a directed edge A → B. To find callers of B, follow edges in reverse. Breadth-first search visits each reachable function once, preventing cycles and finding one shortest path per caller.
3. [The report](../repograph/report.html) repeats the traversal in the browser when you select another function. Highlighted lines show call sites. A path suggests where to investigate. Actual behavior depends on runtime inputs and tests.

This is a static approximation. Simple absolute and relative imports and aliases work. A top-level `src/` is treated as an import root. Methods, dynamic dispatch, local imports, decorators, rebinding and duplicate definitions may yield missed or incorrect edges. Invalid UTF-8 or unsupported syntax produces a warning. See [test cases](../tests/test_graph.py).

## Repository chat

The browser defaults to static evidence. API clients can request the same behavior by including `"source_only": true` in the chat JSON. Opting into drafts allows a configured model to receive relevant excerpts. Reimport older snapshots to index methods and classes.

Index with `POST /workspace` and reuse the returned snapshot in `POST /chat`. For example, after opening Requests, send the following payload with the actual snapshot ID.

```json
{"snapshot":"<64 lowercase hex characters>","query":"How does it prepare the request?","previous":"Explain Session.request"}
```

Paste a public repository URL or enter `owner/repo`. Only the repository root is accepted. Press Enter to send and Shift + Enter for a new line. **Stop waiting** cancels the browser request. Server computation can continue. **Copy answer** includes the question and numbered GitHub links.

The browser uses session storage to restore the most recent imported workspace and up to twelve exchanges per snapshot after refresh. This includes source snippets. Storage limits or browser settings can prevent restoration. A `#workspace` URL depends on that tab’s data. To share a reference, use the GitHub links in the answer. Only the preceding question travels with a follow-up. **Clear chat** removes this snapshot’s saved conversation. Undo is available until you submit a new question or leave the workspace. The backend stores indexed source in PostgreSQL. For native inference set `REPOGRAPH_LLM_URL` to a trusted local OpenAI-compatible chat completions endpoint supporting JSON schema. This endpoint receives questions and selected source excerpts.

Chat answers implementation questions about Python files and Jupyter code cells, including in mixed-language repositories. Ask `Where is order tracking implemented?` or name a method such as `Serializer.loads`. The answer may point to a caller if the definition is outside the repository. Common names and dynamic references can be ambiguous. JavaScript and TypeScript remain available in the separate graph and code search views.

Ask `What is this project about?` or `Summarize the README` for an indexed README in any language stack. The assistant prefers root documentation and can use a nested README. Brief summaries quote indexed material and can miss the purpose if the introduction is incomplete. Named documents use cell, page or table references. If no keyword evidence matches, a local embedding model can suggest similar passages. Scores are heuristic and no model learns from your chat.

The archive limits still apply. Additional text files have a separate budget of 500 files and 5 MiB total with a 512 KiB per-file cap. Hidden paths, vendored dependencies and common generated files are skipped. The assistant retains at most 30,000 source sections. Each answer uses up to ten relevant passages, not the full repository in a single prompt. The server constructs commit URLs and validates citation IDs. Generated prose can still misinterpret a passage. Review the snippets before relying on a claim. The recorded routing benchmark does not measure chat quality.

### Model and pipeline questions

Try “Where does it load pretrained weights or checkpoints?” followed by “Trace the inference pipeline across files from input to prediction.”

The source assistant parses Python calls and notebook cells. Supported patterns include Transformers checkpoint calls, PyTorch state dictionaries, Keras model loaders, OpenCV DNN readers, and common estimator constructors. A serialized artifact might contain configuration, features, or model data. Inspect the cited caller before interpreting it as a trained model. RepoGraph never deserializes these artifacts or runs the indexed project.

For inference questions, the assistant picks an entry point using the static call graph. It follows arguments into Python functions, tracks assignments and tuple returns, and checks which expressions feed a prediction. Calls to the same helper with different flags are analyzed separately. If two branches could supply different inputs, the answer flags uncertainty. Model setup appears separately because a reachable loader alone does not establish that its weights were used.

This analysis runs on indexed syntax without executing the project. It considers up to five graph edges when choosing the entry point, then follows up to seven nested scopes with a 25,000-step budget. It approximates loops with one iteration. Runtime configuration, mutation, implicit framework hooks, file handoffs, and notebook cell ordering can obscure data dependencies. Partial traces show candidate call sites when input tracking cannot resolve a path. Check the cited branches before drawing conclusions about runtime behavior.

## Exploring an indexed commit

**Overview** shows a README excerpt when available, file counts by type and an expandable index of files with content. The Python parser can also count empty modules. The two totals measure different things. Select a frequently called function to explore it. Multiple calls from the same function count as one caller.

**Knowledge graph** starts with direct callers and callees. Follow the arrows from caller to callee. Choose a direction, expand to two or three hops, or exclude tests. Upstream and downstream paths are traversed separately. The diagram displays up to 24 functions, including the selected function. The list below it retains all resolved direct call sites, including tests and repeated calls. Select a function name to change focus or a line number to inspect the commit on GitHub.

**Explain function**, **Explain class** or **Explain method** submits the selected qualified name to chat. **Explain project** requests an overview. Both start a new question in the current conversation. For supported symbols the answer can include a separate list of statically resolved calls. These examples do not establish runtime order, frequency, or which conditional branches execute. Select **View in graph** to return to the relevant symbol. A repository without module-level Python functions still has an overview and chat.

## Reviewing generated explanations

For a short single-source answer, the assistant can inspect a Python exception handler or a property attached to a returned wrapper. It sends the relevant identifiers and branch outcomes to the local model along with the excerpt. After validating citations, the assistant checks for missing terms and can request one new draft. It keeps the revised text only when it covers more of those details. The extra generation can increase latency. Larger excerpts, multi-source answers and unsupported syntax use the existing generation path.

Open **Evaluation → Answer quality** and switch between **Original set** and **New repositories**. Clear the failures filter to review successful answers too. On the original set, expand an explanation and its earlier answer to compare it with v0.11.0. The new repository tab compares each retest with its first run. Click the source links to check conditions and return values. These examples are recorded runs, so asking the same question again can produce different wording or a different result.

## Reading source answers

The overview and assistant rank passages in the indexed README, prioritizing the root document and purpose statements. The search considers chunks starting within the first 200 lines. A short or outdated README can still give an incomplete description. Follow the citation to check the original wording.

Model answers show up to seven representative sites. Loading a file alone does not establish its contents. A partial pipeline means the analyzer could identify individual operations but could not verify every connection. Dynamic dispatch and configuration-dependent paths can require manual inspection.
