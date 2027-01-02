# Changelog

## 1.0.8 — Evidence retrieval and demo walkthrough

- Rank Python implementation, documentation and test passages together. Local AI mode adds MiniLM reranking and model-selected source IDs.
- Follow graph neighbors and inspect possible decorators. Reject invalid citations and fall back to source analysis when a draft fails checks.
- Add a browser walkthrough and [blind comparison](evaluation/SEMANTIC_REVIEW.md) covering 12 questions on three public repositories.

## 1.0.7 — Python usage and behavior

- Extract Python examples from documentation and display the referenced setup and call in a copyable block.
- Link repeated calls to persistent state checks and match documented exceptions to ordered operations on the same object.
- Resolve qualified method names with underscores and distinguish overloaded signatures from their implementation.
- Publish the [blind review and known failures](evaluation/USAGE_REVIEW.md).

## 1.0.6 — Browser answer quality

- Trace CSV handoffs between notebooks and label static inferences.
- Explain documented examples, error conditions and direct Python calls with source references.
- Keep smaller files searchable when a Python file exceeds the browser limit and flag partial coverage.

## 1.0.5 — Source answer reliability

- Skip quoted sample output when selecting README summaries and recognize project descriptions with parenthetical aliases.
- Exclude training scalers, tokenizer decoding and shell commands from common prediction or weight-loading matches.
- Explain missing inference evidence instead of returning unrelated file traversal paths.

## 1.0.4 — Repository summaries and evidence quality

- Use the same cited README passage in the overview and assistant. Prefer purpose statements over announcements and setup instructions.
- Explain model loading and prediction steps in plain language and flag incomplete paths.
- Filter common model factories, scheduler state and output transformations from inference evidence.

## 1.0.3 — Branch-aware inference traces

- Follow prediction inputs through calls, assignments, tuple extraction and branch conditions in indexed Python code.
- Separate conditional input evidence from model setup. Avoid treating warm-up calls or post-prediction resizing as input evidence.
- Add regression tests for conflicting branches, reassignment, nested calls, return values and aliased imports.

## 1.0.2 — Pretrained models and multi-file pipelines

- Reassemble Python sections at their original line offsets before inspecting model calls. Preserve notebook cells as separate evidence.
- Find recognized checkpoint readers, explicit weights and model loaders, including common import aliases. Show literal arguments passed to local loader wrappers.
- Connect input, preparation, loading, fitting and prediction sites through static calls. Label operations outside the selected call path separately.

## 1.0.1 — Model and preprocessing evidence

- List recognized estimator calls with Python lines or notebook cells. Keep constructor evidence separate from training and accuracy claims.
- Show preprocessing locations beside each operation. Check executable syntax before suggesting a general data loader.
- Skip promotional links when choosing a README introduction.

## 1.0.0 — Local repository explorer

- Start on the repository overview and open search results in the graph, including projects that only define classes and methods.
- Default browser questions to source analysis. Identify related excerpts, possible matches, incomplete traces and experimental model drafts separately.
- Refresh the pinned demo, screenshots, evaluation summary and installation checks. Keep direct API generation settings backward compatible.

## 0.25.0 — Hybrid search and index coverage

- Embed graph classes and methods alongside functions, retain line anchors and derive the demo snapshot from the current index version. Reimport older workspaces to populate new vectors.
- Combine vector similarity, identifier and text matches, and direct call neighbors. Reduce the weight of examples and tests on implementation queries. The search response includes raw similarity and a hybrid ranking score.
- Group repeated defaults and preserve conditional blocks in selected steps. Add [separate search and answer measurements](evaluation/INDEX_REVIEW.md).

## 0.24.0 — Feature lookup and explanations

- Combine embedding matches with Python names, owning classes and source terms when direct feature lookup is inconclusive.
- Use question context to distinguish namesakes. Show separately requested methods without inferring a call between them.
- Explain simple default replacements, nested functions, calls, returns and error branches with source citations.
- Add five regression tests and a [blind review](evaluation/EXPLANATIONS_REVIEW.md) with a separate clarity assessment.

## 0.23.0 — Python reasoning and source verification

- Recognize explicit Python-side requests that mention another language. Distinguish module-level functions from same-named methods.
- Retrieve bounded complete Python bodies and show conditions, defaults and returns with source links. Include method references passed to handlers without assuming that callbacks run immediately.
- Check explicit Python exception and literal default claims against parsed production snippets. Add eight regression tests and a [fresh blind evaluation](evaluation/FOCUS_REVIEW.md).

## 0.22.0 — Feature discovery and call paths

- Rank Python implementation candidates using names, owning classes and short docstrings. Label uncertain matches and show the source location.
- Follow named intermediate calls in order, connect explicit keyword arguments to parameters, and recognize direct awaited returns and same-class property reads.
- Add six regression tests and a [30-question review](evaluation/DISCOVERY_REVIEW.md) on six new repositories.

## 0.21.0 — Python and document chat

- Route short repository summaries to indexed documentation and distinguish style instructions from search terms. Use existing embeddings as a fallback for unfamiliar wording.
- Limit implementation chat to Python and Jupyter notebooks in mixed repositories. Retain the separate JavaScript and TypeScript graph and search views.
- Improve notebook feature locations, CSV header selection and PDF abstract retrieval. Add [workspace checks](evaluation/WORKSPACE_CHECKS.md).

## 0.20.1 — Conditional evidence

- Preserve earlier branch conditions and omit outcomes when their full conditions exceed the safety bound. Added regression tests for nested alternatives and long checks.

## 0.20.0 — Local evaluation build

- Recover longer function bodies, connect callback actions to registration sites and trace returned results and loop operations.
- Preserve more README context around examples. Add a [30-question trace review](evaluation/TRACE_REVIEW.md).

## 0.19.1 — Local reliability patch

- Reject selected unsupported claims about returned exceptions, rethrows, missing values and callbacks registered after an early exit.
- Preserve valid independent paragraphs when a model sends malformed items.
- Keep the graph selection and retry evidence when using Explain method.
- Add nine regression tests and distinguish retrieval scores from generated answer quality in the [interview walkthrough](docs/demo.md).
- Clarify the status assignment order in the Express reference answer. The original grade is unchanged. See the [regression review](evaluation/INTEGRITY.md).

## 0.19.0 — Local evaluation build

- Trace selected arguments, callbacks and returned values through resolved calls.
- Tighten branch and citation checks and preserve supported follow-up statements.
- Add 30 regression questions and a [verification and flow review](evaluation/FLOW_REVIEW.md). Multi-hop answers remain incomplete.

## 0.18.0 — Local evaluation build

- Added owner-scoped method selection, bounded directed call traversal, source-linked branch summaries and implementation-first evidence selection for behavior questions.
- Extended the model comparison to six public cases. See the [multi-hop evaluation](evaluation/MULTIHOP_REVIEW.md) for import failures, evidence limitations and the separate hosted comparison.
- Preserved symbol navigation and graph focus for direct explanation and call-list requests.

## 0.17.0 — Local evaluation build

- Pass source-linked syntax observations into generation and check for incompatible outcomes across generated paragraphs.
- Added a direct path for explicit guard questions, longer multiline examples and an opt-in compatible HTTPS provider.
- See the [paired model comparison and blind review](evaluation/LEDGER_REVIEW.md) for measured limitations.

## 0.16.0 — Local evaluation build

- Added conservative branch checks for small Python, JavaScript and TypeScript functions and filters for unsupported claims and detached conditional clauses.
- Check named prerequisites before installation guidance. Retain adjacent example lines, combine independently answered questions and flag some missing answer components.
- Added [six new repository evaluations](evaluation/RELIABILITY_REVIEW.md). Generated answers still require source review.

## 0.15.0 — Local evaluation build

- Added query planning, role-aware source retrieval and a control-flow pass for Python, JavaScript and TypeScript.
- Added independent checks for each generated sentence and separate handling of comparative and ordered questions.
- Added an optional local 7B coding model alongside the standard 3B model. See [deployment](docs/deployment.md) and the [evaluation protocol](evaluation/REASONING_REVIEW.md).

## 0.14.0 — Local candidate

- Added bounded graph traversal, method and branch selection, README examples and supporting test retrieval.
- Added checks on generated identifiers, ordering, extrema and termination claims. These checks cannot establish general semantic correctness.
- Added table year ranges and a bounded wait for concurrent search and indexing requests.
- Documented a [second blind review](evaluation/BLIND_REVIEW.md) separately from regression results. The earlier dashboard remains historical.

## 0.13.0 — Local candidate

- Added bounded notebook, dataset and PDF extraction with file coverage warnings and source previews.
- Added direct evidence answers, checks on generated filenames and quantities, and clearer handling of missing evidence.
- Added a [five-repository review](evaluation/REPOSITORY_REVIEW.md) covering imports, reopening, answers and citations. Existing quality dashboards describe earlier evaluations.

## 0.12.0 — Local release candidate

- Added source-guided review and a bounded second draft for short exception handlers, validation guards and returned wrapper properties.
- Added a separate evaluation set for MarkupSafe, escape-string-regexp, pretty-ms and ts-extras. The dashboard preserves earlier answers for comparison.

## 0.11.0 — Local release candidate

- Added JSX rendering and event bindings, HTTP candidates, Express, Flask and FastAPI route analysis with source links. Reanalyze existing repositories to build graph version 4.
- Added a separate answer quality dashboard, a repeatable seven-repository benchmark and per-question regression checks.
- Updated explanation prompts to cover early returns and exception conditions.

## 0.10.0 — Local release candidate

- Added graph-based path answers, source-backed definition lookups, checks for unsupported function names in generated claims and Python context manager resolution.
- Added JavaScript and TypeScript parsing, class navigation, direct call analysis, impact paths and top-level semantic search.
- Refresh previously saved repositories by analyzing their URLs again.

## 0.9.0 — Local release candidate

- Added class, method and inheritance navigation, class impact analysis and qualified symbol answers.
- Added streamed source previews, local Qwen explanations, citation validation and chat export.
- Added searchable indexed files, per-line GitHub links and direct navigation from source to graph.
- Added revision-specific workspace URLs and recent shortcuts. Reimport older projects to enable restoration.
- Added one-command startup and checks for saved revisions, source lines, method evidence and local generation.

## 0.8.0 — Local preview

First local release candidate.

- Python CLI with an offline checkout example and HTML impact report.
- Public GitHub snapshot ingestion with commit-pinned code references.
- React and TypeScript workspace for graph exploration, semantic search and impact analysis.
- PostgreSQL with pgvector, rule-based retrieval routing and optional local evidence selection.
- Reproducible retrieval measurements on Requests, python-dotenv and Tomli.
- Docker Compose, health and readiness endpoints, automated build checks and a demo smoke test.

Known limits include top-level Python functions, bounded repository sizes and a single-user local deployment. See [the project overview](README.md) for measured results and scope.
