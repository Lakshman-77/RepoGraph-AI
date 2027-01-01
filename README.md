# RepoGraph AI

[![Release checks](https://github.com/Lakshman-77/RepoGraph-AI/actions/workflows/tests.yml/badge.svg)](https://github.com/Lakshman-77/RepoGraph-AI/actions) · [MIT license](LICENSE) · [Security](SECURITY.md)

**Find a symbol, trace its callers and inspect the source before changing code.** RepoGraph turns a public GitHub repository into a local, searchable call graph pinned to one commit.

**[Try the live demo](https://lakshman-77.github.io/RepoGraph-AI/)** · No installation or sign-in required.

Paste a public GitHub URL or enter `pallets/markupsafe`. Select **Analyze**, open **Source assistant** and ask **Where is escape implemented?** Follow the numbered links to the indexed commit. You can also [open the preloaded sample](https://lakshman-77.github.io/RepoGraph-AI/#demo) to explore the call graph and impact analysis.

The hosted app downloads public default-branch archives up to 16 MiB. Python files over 512 KiB are skipped with a coverage warning. Python analysis, source search and questions run in your browser. It also reads notebooks, README files and CSV summaries. Use the local setup for JavaScript and TypeScript graphs, PDF extraction, vector search and optional model-generated drafts.

[Quick start](#quick-start) · [One-minute demo](#one-minute-demo) · [Architecture](#architecture) · [Evaluation](#answer-quality) · [Contributing](CONTRIBUTING.md)

![The call graph and source preview for Serializer.loads](docs/screenshots/graph.png)

[Home](docs/screenshots/landing.png) · [Overview](docs/screenshots/overview.png) · [Search](docs/screenshots/search.png) · [Impact](docs/screenshots/impact.png) · [Source assistant](docs/screenshots/assistant.png) · [Evaluation](docs/screenshots/evaluation.png) · [Mobile](docs/screenshots/mobile.png)

| Task | How it works |
| --- | --- |
| Locate a feature | Hybrid search ranks functions, methods and classes using MiniLM embeddings, source terms and nearby calls. |
| Assess a change | Follow direct and indirect callers, including tests, and inspect each call site. |
| Check the evidence | Open a source preview or an exact GitHub permalink. The browser uses static analysis and indexed excerpts by default. |

Python, JavaScript and TypeScript support code exploration. The source assistant focuses on Python, notebooks and documents. No paid API key is required.

## Quick start

Use Docker with Compose, Python 3.9+, a POSIX shell and OpenSSL. From the repository root, start the stack and verify the demo in one step.

```sh
sh scripts/start.sh
```

Open [RepoGraph AI](http://127.0.0.1:8780/) and select **Open demo**. The first build installs CPU inference dependencies. The startup check downloads a pinned GitHub archive and the embedding model. Subsequent runs reuse local volumes.

To verify the running service with Python 3, run `python3 scripts/smoke.py --demo`. Stop the stack with `docker compose --profile chat down`. This also stops the optional model and preserves the database. See [deployment and troubleshooting](docs/deployment.md) for database configuration, cache behavior and release checks.

**Without Docker** follow the [native setup](docs/usage.md). For an offline call trace with only Python 3.9 or newer, run

```sh
python3 -m repograph examples/checkout pricing.calculate_tax --html
```

Open `report.html` to see why two endpoints depend on the tax calculation. No code from the checkout example is executed.

## Local chat

For generated explanations, use Python 3 and curl to fetch the pinned Qwen2.5-3B-Instruct Q4_K_M weights (1.93 GB, allow 4 GB of temporary space), then launch the private llama.cpp service.

```sh
sh scripts/start.sh --chat
```

In **Source assistant**, turn on **Allow experimental AI drafts** to allow generation when a model is configured. Source analysis can still answer directly. Static call paths show possible relationships and generated drafts can be wrong. Check the linked code before relying on a result.

The browser sends `source_only: true` by default. Direct API clients can set this field on `POST /chat` to skip generation. Omitting it retains the earlier API behavior. An [optional remote provider](docs/deployment.md#optional-remote-generation) can receive selected source passages and questions when enabled. Weights are excluded from Git. See [model terms](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/main/LICENSE).

## One-minute demo

1. Select **Open demo** to load `pallets/itsdangerous` at revision `672971d`.
2. Open **Code search** and enter `Serializer.loads`. Expand the first match at line 328 and choose **Open in graph**.
3. Choose **Explain method**. Follow citation **[1]** to check the [retry loop at lines 337–343](https://github.com/pallets/itsdangerous/blob/672971d66a2ef9f85151e53283113f33d642dabd/src/itsdangerous/serializer.py#L337-L343).
4. Select **View loads in graph → Analyze impact**. The pinned revision has seven direct and five indirect callers with tests included.

See the [walkthrough](docs/demo.md) for the architecture, trade-offs and benchmark interpretation.

## Trace a call across files

Open a repository and ask one of these questions in **Source assistant**. The graph finds a shortest directed path and cites each call. Changing branches or upgrading the parser requires analyzing the URL again.

| Repository | Question |
| --- | --- |
| [Requests](https://github.com/psf/requests) | Trace from requests.api.get to Session.send |

[Language coverage and limits](docs/usage.md#language-coverage) describes which links the parser can resolve.

## Ask about mixed repositories

Try `Explain the repo in brief`, `Where is order tracking implemented?` or `Summarize the PDF report`. Implementation answers use Python and notebook source. For other languages use the README for context and the separate graph or search views for supported symbols. The assistant can locate notebook calls without running cells. Table answers use summaries and headers. Scanned PDFs require a text layer.

[See the routing and retrieval checks](evaluation/WORKSPACE_CHECKS.md) for the scope of these tests.

## Answer quality

The [1.0.7 usage and behavior review](evaluation/USAGE_REVIEW.md) shows five previously missed questions now answered with citations. On four additional projects, all eight summaries and definition lookups passed. None of the 16 usage and behavior answers met the full standard. For these questions, check examples and control flow against the source.

In the [1.0.6 browser evaluation](evaluation/PUBLIC_REVIEW.md), the assistant answered all six project summary and definition questions on three fresh repositories. It declined three unsupported premises, partially explained one trace and missed five usage or behavior questions. Use the numbered citations to check implementation details.

For a notebook demo, analyze [Fertility-Prediction-ML](https://github.com/Lakshman-77/Fertility-Prediction-ML) and ask **How does the raw CSV become the input to the random forest? Trace it across notebooks.** Check the matching filenames in the linked cells. The app reads saved code and outputs without executing notebooks.

The [v0.25 held-out evaluation](evaluation/INDEX_REVIEW.md) covered six new public projects. Of 18 code questions, the expected definition ranked first 14 times and in the top five 17 times. Chat fully answered nine. Twelve questions named a symbol. On the six feature descriptions, the target ranked first twice. Only two of twelve behavior and trace explanations met the clarity standard.

These results motivated the source-first browser workflow in v1.0. They describe the earlier build. Search and chat were tested separately. [Earlier retrieval benchmarks](evaluation/README.md) and [answer checks](evaluation/QUALITY.md) used different datasets.

## Architecture

```mermaid
flowchart TD
    UI["React + TypeScript"] --> API["FastAPI"]
    API -->|index| GH["GitHub snapshot pinned to SHA"]
    GH --> AST["Python AST and Tree-sitter worker"]
    AST -->|call sites| DB[("PostgreSQL + pgvector")]
    AST -->|symbol windows| ML["MiniLM embeddings"]
    ML --> DB
    API -->|chat| T["Symbol resolution and source retrieval"]
    T --> DB
    T --> Q["Optional model explanation"]
    Q --> C["Citation validation"]
    C --> UI
    API -->|route| R["Rule-based router"]
    R --> S["Symbol lookup"]
    R --> V["Vector search"]
    R --> G["Forward or reverse BFS"]
    S --> DB
    V --> DB
    G --> DB
    DB --> E["Ranked snippets and cited call paths"]
    E --> UI
```

- [Indexing](repograph/snapshot.py) scans a bounded ZIP in a separate process. [The parser](repograph/index.py) resolves simple absolute and relative imports and records call locations.
- [Search](repograph/search.py) embeds 192-token windows with a 32-token overlap. Embeddings and call edges share a snapshot key and transaction.
- [Routing](repograph/router.py) chooses exact lookup, vector retrieval, directed calls or a hybrid. Ambiguous names can trigger clarification. [Graph traversal](repograph/graph.py) retains one shortest path per reachable function.
- [Workspace chat](repograph/chat.py) returns graph facts or generates explanations from retrieved excerpts with the configured model. The server constructs citation URLs. The separate [path selector](repograph/answer.py) can rank verified paths for the graph API.

## Notebook and dataset questions

With the chat profile running, import a small public notebook project. Ask `What files were indexed?` to check coverage. Try `Where is the train-test split defined?`, `How many rows are in train.csv?` or `Does the README agree with the saved test accuracy?`. Substitute a filename from Overview. Open a citation to inspect the notebook cell, table summary or PDF page. Reimport older snapshots to collect this evidence.

The assistant can answer directly from indexed facts, retrieve graph locations, or request a model explanation. Some questions return excerpts or an explicit lack of evidence. Check the [repository review](evaluation/REPOSITORY_REVIEW.md) and [extraction limits](docs/usage.md#document-coverage) before interpreting a result.

## Scope and privacy

The workspace is designed for small public repositories. The knowledge graph covers module-level functions, classes and their methods. Filter by symbol type, open a class and select a method to trace its callers or ask for a Python explanation. Try `What does Serializer.loads call?` in the demo. Hybrid search indexes functions, class previews and methods. It ranks distinct symbols using vectors, source words and direct graph neighbors. Reimport older repository URLs to build the new index. The local limit of 1,000 chunks includes methods and classes. The retrieval benchmark covers Python. The explanation benchmark also covers JavaScript and TypeScript. Method dispatch, dynamic calls, re-exports and runtime behavior can produce missed or incorrect links. A path indicates potential impact. Confirm actual behavior with tests.

This is a single-user local application. Indexed snippets and vectors persist on your machine. Read [security and privacy](SECURITY.md) before loading sensitive code or considering hosted access. The interface has no authentication.

## Project resources

[API and CLI guide](docs/usage.md) · [Release checklist](docs/release.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE) · [Third-party components](NOTICE.md)
