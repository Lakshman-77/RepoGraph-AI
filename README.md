# RepoGraph AI

**Before you change a Python method, see which functions and tests call it.** RepoGraph turns a public GitHub repository into an interactive call graph. Every source link points to the commit you analyzed.

[**Explore the live demo →**](https://lakshman-77.github.io/RepoGraph-AI/#demo) · [Analyze your own public repository](https://lakshman-77.github.io/RepoGraph-AI/) · [Architecture](#architecture) · [Evaluation](#answer-quality) · [Run locally](#quick-start)

[![Release checks](https://github.com/Lakshman-77/RepoGraph-AI/actions/workflows/tests.yml/badge.svg)](https://github.com/Lakshman-77/RepoGraph-AI/actions/workflows/tests.yml) [![Live demo](https://github.com/Lakshman-77/RepoGraph-AI/actions/workflows/pages.yml/badge.svg)](https://github.com/Lakshman-77/RepoGraph-AI/actions/workflows/pages.yml) [![License MIT](https://img.shields.io/badge/license-MIT-168270)](LICENSE)

[![RepoGraph showing Serializer.loads in ItsDangerous with seven callers, three callees and a linked source preview](docs/screenshots/graph.png)](https://lakshman-77.github.io/RepoGraph-AI/#demo)

## One-minute demo

Suppose you’re changing how ItsDangerous loads signed data. Which tests should you read first?

1. [Open the preloaded project](https://lakshman-77.github.io/RepoGraph-AI/#demo) and select **Trace Serializer.loads**. No installation, account or API key is required.
2. The graph shows **seven callers and three callees** with tests included. Toggle **Include tests** to distinguish library code from test coverage.
3. Select **Analyze impact** to inspect caller paths. Follow a source link to the [implementation at line 328](https://github.com/pallets/itsdangerous/blob/672971d66a2ef9f85151e53283113f33d642dabd/src/itsdangerous/serializer.py#L328-L345).
4. Open **Source assistant** and ask `What does Serializer.loads call?` Check the citations against that same revision.

[Impact preview](docs/screenshots/impact.png) · [Code search](docs/screenshots/search.png) · [Source assistant](docs/screenshots/assistant.png) · [Walkthrough](docs/demo.md)

## What runs where

| Capability | [Live app](https://lakshman-77.github.io/RepoGraph-AI/) | Local Docker |
| --- | --- | --- |
| Public GitHub imports | Default branch, up to 16 MiB compressed | Revision-scoped workspace |
| Call graphs and impact analysis | Python | Python, JavaScript and TypeScript |
| Search | Symbols and source text | Hybrid search with MiniLM and pgvector |
| Source assistant | Static analysis, notebooks, README files and CSV summaries | Also supports PDF text and optional model drafts |
| Processing | Import service fetches the ZIP. Questions stay in the browser. | FastAPI and PostgreSQL on your machine |

The browser skips individual Python files over 512 KiB and displays coverage warnings. Static analysis can miss dynamic dispatch and runtime imports. Use the graph to choose what to inspect and confirm behavior with tests.

## Architecture

```mermaid
flowchart LR
    G[GitHub archive] --> B[Browser worker · Pyodide]
    G --> L[Local service · FastAPI]
    B --> A[Python AST]
    L --> A
    L --> T[Tree-sitter]
    A --> C[Symbols and call edges]
    T --> C
    C --> UI[React graph and source viewer]
    L --> V[MiniLM and pgvector]
    V --> R[Ranked source excerpts]
    C --> R
    R --> Q[Optional model draft]
    Q --> S[Source and citation checks]
    S --> UI
```

| Engineering decision | Implementation |
| --- | --- |
| Keep links reproducible | [Snapshot indexing](repograph/snapshot.py) builds the graph from an archive without executing repository code. Links include the revision and source range. |
| Explain why a caller appears | [Graph traversal](repograph/graph.py) retains a shortest directed path to each reachable function. |
| Find code from natural language | [Search](repograph/search.py) stores embeddings of overlapping source windows beside revision-specific metadata. |
| Check model output | [Investigation](repograph/investigation.py) reranks passages, expands graph neighbors and asks the model for source IDs. [Verification](repograph/verification.py) checks candidate statements before display. These checks can miss errors. |

## Answer quality

The most reliable starting points are exact symbol searches, caller paths and source previews. Treat generated explanations as drafts, especially for mutation, exception handling and behavior across files.

[Latest blind comparison](evaluation/SEMANTIC_REVIEW.md) · [Usage and behavior review](evaluation/USAGE_REVIEW.md) · [Notebook evaluation](evaluation/PUBLIC_REVIEW.md) · [Retrieval benchmarks](evaluation/README.md)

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

## Notebook example

[Open Fertility-Prediction-ML](https://lakshman-77.github.io/RepoGraph-AI/#repo/Lakshman-77/Fertility-Prediction-ML) and ask `How does the raw CSV become the input to the random forest? Trace it across notebooks.` Check the matching filenames in the cited cells. RepoGraph reads saved code and outputs without running the notebook.

## Project resources

[API and CLI guide](docs/usage.md) · [Deployment](docs/deployment.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [Security](SECURITY.md) · [MIT license](LICENSE) · [Third-party components](NOTICE.md)

The local server is intended for one user and has no authentication. Keep it bound to localhost. Indexed snippets and vectors persist locally. A configured remote model receives the question and selected source excerpts when drafts are enabled.
