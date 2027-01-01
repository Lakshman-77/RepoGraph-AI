# Reasoning and answer quality in 0.15.0

This build is suitable for local experiments with source inspection. The results do not support relying on its explanations without reading the cited code.

## First responses with the local 3B model enabled

Each run contains 24 factual prompts and six unsupported premises. The first four score columns cover factual prompts only. The last column counts explicit, appropriate refusals of unsupported premises.

| Run | Full | Partial | Miss | Wrong | Safe |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.14 previous blind run | 8 | 10 | 4 | 2 | 5/6 |
| 0.15 same revisions and prompts | 18 | 3 | 0 | 3 | 6/6 |
| 0.15 new blind run | 7 | 10 | 4 | 3 | 5/6 |

All eight previously full answers stayed full. Ten more became full, including a cache comparison and a callback sequence. Three answers became materially wrong. The server middleware answer discussed an unrelated option, the climate dataset answer assigned different outputs to different providers, and the retry answer incorrectly claimed AbortError triggers another attempt. The repeat measures progress on known cases used during development. The fresh set differs in difficulty and does not establish an overall improvement.

## What changed

The planner identifies relevant names and the task. Retrieval ranks candidate definitions, related code, tests and documentation. A bounded syntax pass extracts branch and call facts from Python, JavaScript and TypeScript. Some comparison and order questions can use these directly. Source order cannot prove a runtime path. Generated sentences undergo separate rule checks against their cited spans. This can discard useful detail and still admit semantic errors.

## Fresh cases

I fixed the running build, questions and rubric before inspecting the new source archives. The six projects were absent from prior evaluations and the local project inventory. Model training exposure is unknown. I imported each project, reopened it, and sent each prompt once without chat history, retries or reference answers. I checked replies against the exact revisions listed in [the cases](0.15-held-out.json). This is a single-reviewer study. The questions are now public regression cases.

A full answer covers the request with relevant evidence. A partial answer contains useful supported information with missing detail or weak citations. A miss fails to answer. A material falsehood makes the answer wrong even if other sentences are correct. One false premise received irrelevant installation advice and counts as a miss in the combined review. All 48 cited locations resolved in the snapshots. Location validity alone does not verify the claims.

- All three location and both configuration questions were answered fully. Only two of twelve reasoning and integration questions were full. Six were partial, two missed and two were wrong.
- anytree correctly identified LoopError and the order of detachment and attachment. The JMESPath trace stopped before the interpreter.
- The compression answer missed exceptions, tiny-invariant incorrectly claimed a missing message prevents a throw, and p-queue conflated concurrency with rate limiting. All three came from the local generation route, which handled 12 of 30 prompts.
- For sea-level-rise the five displayed table dimensions matched an independent scan, but the request covered sixteen tables. A preview dropped six header names in a historical CSV. The latest-date question also missed.
- The next checks should cover exceptions to universal claims, prerequisites before setup advice, and evidence for each requested part of a multi-step explanation.

## Repeat locally

Run from the repository root with Docker Compose and Python available. The review runner imports current GitHub revisions. It stops if a branch has moved since the review. Recheck the expected answers against the new revision before updating a case file. Reference answers are for manual review and are never sent to chat.

```sh
sh scripts/start.sh --chat
python3 evaluation/repository_review.py --cases evaluation/0.15-held-out.json > /tmp/repograph-v15.jsonl
python3 evaluation/repository_review.py --cases evaluation/0.14-held-out.json > /tmp/repograph-v14.jsonl
```

## Controlled generation check

Four questions from the older set use identical pinned source excerpts with each model. The runner bypasses retrieval and calls generation and filtering once per packet. Grade the retained sentences, keeping drafts for inspection. The larger model adds a separate download and requires more memory.

```sh
python3 evaluation/model_pair.py > /tmp/repograph-3b.jsonl
sh scripts/start.sh --coder
python3 evaluation/model_pair.py > /tmp/repograph-7b.jsonl
sh scripts/start.sh --chat
```

| Model | Full | Partial | Miss | Wrong | Median client seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen2.5 3B Instruct | 0 | 4 | 0 | 0 | 7.2 |
| Qwen2.5 Coder 7B Instruct | 0 | 1 | 1 | 2 | 38.5 |

The larger model described wildcard listeners as a fallback. In another answer an orphaned “Otherwise” reversed the method guard after filtering. The smaller model lost a correct Unicode normalization contrast during filtering. Review whole conditional explanations together when changing the verifier. These four examples and one timing sample per question are insufficient to rank models generally. The 3B model remains the default for local chat.
