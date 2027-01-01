# Third-party components

The [project license](LICENSE) applies to original RepoGraph AI code. Dependencies, downloaded models and analyzed repositories have their own terms. The source release excludes installed packages, model weights, third-party repository archives, database files and generated source previews.

- Optional coding model · [Qwen2.5 Coder 7B Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF). Weights are downloaded separately and checked against the pinned digest. Review the model card and terms before redistribution.
- [Python dependencies](requirements.txt) include FastAPI, Uvicorn, HTTPX, Tree-sitter and its JavaScript and TypeScript grammars. [Search dependencies](requirements-search.txt) add Sentence Transformers, Psycopg and pypdf.
- [Web dependencies](web/package.json) include React, Dagre, Prism, Lucide and locally served Inter and JetBrains Mono fonts. See the [web lockfile](web/package-lock.json) and [demo lockfile](demo/package-lock.json) for package versions and metadata.
- The optional native database uses PGlite. Docker Compose uses PostgreSQL with pgvector.
- The embedding model is [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). The optional path selector is [SmolLM2-360M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct). Model revisions are pinned in the Python loaders.
- Optional local chat uses [llama.cpp](https://github.com/ggml-org/llama.cpp) and a [quantized Qwen2.5-3B-Instruct model](https://huggingface.co/bartowski/Qwen2.5-3B-Instruct-GGUF). Review the [model license](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/main/LICENSE).
- [ItsDangerous](https://github.com/pallets/itsdangerous) provides the public demo. The bundled sample contains symbol and call-site metadata. The [benchmark](evaluation/README.md) identifies the exact Requests, python-dotenv and Tomli commits used for measurement.

For binary or container redistribution, review the included packages and fonts and preserve their applicable license notices.

The [answer benchmark](evaluation/QUALITY.md) includes generated explanations and source links for the pinned public repositories listed in the [runner](evaluation/quality.py).

The [browser demo](deploy/pages/package.json) runs the unmodified [Pyodide distribution](https://github.com/pyodide/pyodide/tree/0.29.3) under [MPL 2.0](https://www.mozilla.org/MPL/2.0/). Its public build includes the pinned ItsDangerous source and its [BSD license](https://github.com/pallets/itsdangerous/blob/672971d66a2ef9f85151e53283113f33d642dabd/LICENSE.txt).
