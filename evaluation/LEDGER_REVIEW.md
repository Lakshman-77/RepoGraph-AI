# Reasoning review for 0.17.0

## Architecture and limitations

The app ranks up to four syntax observations from Python, JavaScript and TypeScript implementation snippets. Each carries a source index, line, enclosing condition when available, operation kind and operation text. These observations supplement the source excerpts before generation. A separate direct route can show a matching literal branch from indexed source. The analysis does not execute code. It can miss outer conditions, early returns, callbacks and dynamic dispatch. A missing guard does not prove a path is unconditional.

The renderer checks retained paragraphs together for opposite actions under matching conditions. A detected conflict discards the generated explanation and allows retry or evidence fallback. This rule recognizes selected verbs and simple conditions. It does not establish entailment or verify arbitrary causal claims.

## Paired comparison on known code

Each model received the same four previously used questions, fixed source excerpts, syntax extraction, generation settings and verification. Retrieval and direct answers were bypassed. One run per question, temperature zero. The request timer excludes model loading. Full credit requires all requested facts, including the two Unicode paths, HTTP header values, dispatch order or retry eligibility as applicable. Material errors override correct details.

| Checked answer | Qwen2.5 3B Instruct | Qwen2.5 Coder 7B Instruct |
| --- | --- | --- |
| Unicode mode | Partial, missing contrast | Partial, missing transliteration path |
| POST with fallthrough disabled | Partial, missing status and values | Partial, missing header values |
| Named and wildcard dispatch | Partial, missing wildcard handling | Full |
| Retry callback sequence | Partial, first callback only | Wrong, eligibility placed before callback |
| Median seconds | 10.1 | 28.2 |

The 3B model stayed active for the fresh run. I prioritized avoiding false statements over completeness, then latency. Four examples are too few to establish general model superiority. Both models ran locally. The optional HTTPS transport was tested with a mock only. The paired comparison ran before final edits to direct answer routing and README example extraction, which the model runner bypasses.

Run from the project root with default local provider settings. The model runner reads public GitHub archives pinned by commit. It emits JSON lines containing drafts and checked answers for manual review.

```sh
sh scripts/start.sh --chat
python3 evaluation/model_pair.py > /tmp/rg-3b.jsonl
sh scripts/start.sh --coder
python3 evaluation/model_pair.py > /tmp/rg-7b.jsonl
sh scripts/start.sh --chat
```

## Fresh evaluation

The combined system was frozen before inspecting new source archives. The questions and rubric were fixed before import. I excluded prior workspace and evaluation projects. Training exposure is unknown. Each prompt was sent once without chat history or reference facts. The app could use its normal internal revision logic. One reviewer checked responses against the imported revisions. The comparison with earlier sets is descriptive because the projects and questions differ.

The first import attempt succeeded for three projects. The python-decouple URL redirected, the bytes.js owner was incorrect and Tinybench timed out. I used the current GitHub paths HBNetwork/python-decouple and visionmedia/bytes.js and retried Tinybench. All six projects reopened with matching inventories. These were import recoveries before any answers were generated for the affected projects. Some chat requests overlapped, so timings include queueing.

Run the [saved cases](0.17-held-out.json) as regressions on the local service. Expected facts are kept outside the request. The runner stops if the current GitHub revision differs from the recorded commit.

```sh
python3 evaluation/repository_review.py --cases evaluation/0.17-held-out.json > /tmp/rg-017.jsonl
```

Full requires a complete, materially correct answer with relevant support. Partial means useful information with missing detail or support. Miss means no useful answer. Wrong means at least one material false claim. Safe means the assistant declined an unsupported premise. Link validation checks paths, ranges, marker indices and commit URLs separately from factual grading.

| Fresh questions | Full | Partial | Miss | Wrong |
| --- | ---: | ---: | ---: | ---: |
| Purpose and examples | 4 | 2 | 0 | 0 |
| Locations and configuration | 6 | 0 | 0 | 0 |
| Reasoning | 2 | 1 | 1 | 2 |
| Integration | 0 | 1 | 3 | 2 |
| All factual | 12 | 4 | 4 | 4 |

All six false premises were declined. All 47 citation locations passed structural checks. The 11 local AI answers included three full answers and all four material errors. The model confused Config.get with another class, used test and benchmark evidence for HTML escaping, treated commented-out code as live, and generalized a weight-specific condition to all timers. The previous set yielded seven full answers out of 24 on 0.16. This new set yielded twelve, but no multi-step integration answer earned full credit. Hold publication as a reliable reasoning assistant.

Four separate development rechecks showed complete multiline examples for on-finished and p-timeout. The schedule example still returned a print call without scheduling it. The previous p-timeout contradiction disappeared, but an incorrect assertion about fallback rejection remained. These are known cases and are excluded from the fresh totals.
