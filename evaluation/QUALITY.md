# Answer quality benchmark

Use **Evaluation → Answer quality** in the local app to compare the [original questions](quality.py) and the [four new repositories](unseen.py). Expand an answer to see the earlier attempt and the exact commit links. Each generated question was asked twice. The counts below use the same required phrases, source lines and contradiction checks for each before-and-after pair.

| Generated explanations | Attempts passed | Required details with citations | Cited ranges |
| --- | ---: | ---: | --- |
| [Original set, v0.11.0](quality-baseline.json) | 18/24 | 44/52 | 24 valid, 0 invalid |
| [Original set, v0.12.0](quality-results.json) | 24/24 | 52/52 | 24 valid, 0 invalid |
| [New repositories, first run](unseen-first.json) | 7/12 | 19/26 | 12 valid, 0 invalid |
| [New repositories, after review](unseen-results.json) | 10/12 | 24/26 | 12 valid, 0 invalid |
| [Additional JavaScript check](verification-results.json) | 4/4 | 10/10 | 4 valid, 0 invalid |

## What changed

- The original 12 explanation questions span Requests, ItsDangerous, p-limit, Nano ID and Ky. The six misses in the earlier run involved four functions. The updated assistant checks exception handling and normal returns, the complete numeric guard, and the name of a wrapper receiving a property. It can request one revision using source-derived terms. The full run passed 24 of 24 automated checks. Manual inspection then caught a spurious preparation step in the IPv4 explanation. After adding a check for arguments passed through unchanged, we reran both affected attempts. Both passed and the final report uses those two revised answers. The grader sees generated prose with numbered citations. No rubric or example answers are passed to the model.
- The original suite also includes 13 deterministic checks. All five graph answers, three framework answers, four abstentions and one clarification passed. React RealWorld and REST Tutorial supply the framework questions.
- Six new questions covered MarkupSafe, escape-string-regexp, pretty-ms and ts-extras. The labels were frozen before the first run. The first five misses concerned NaN handling, callback invocation and error templates. We updated the citation filter to recognize Number.isNaN and extracted callback and template expressions from syntax trees. The retest measures progress on those questions after inspection.
- The retest recovered all five first-run misses. Two previously successful questions each lost one pass, so the per-question regression check flags them. One MarkupSafe answer described escaping without naming the escape helper. One escape-string-regexp answer omitted the hyphen replacement `\x2d`. The earlier and later attempts are both included. Neither question uses the new exception or callback review path. Repetition can produce different outputs even with temperature zero.
- After these changes we used [two additional questions](verification.py) on is-plain-obj and yocto-queue. All four attempts passed, but manual review found an overstatement. The answer described a blanket restriction on Symbol properties. [The implementation](https://github.com/sindresorhus/is-plain-obj/blob/666df7c10035f7e26f27ec214fe5ae3173435f34/index.js#L6-L7) checks only Symbol.toStringTag and Symbol.iterator. Both queue answers correctly explained the resets of head, tail and size.

## Reproduce

Run from the project root with Docker and GitHub access. The first command starts the pinned local chat service. Allow several minutes for CPU generation.

```sh
sh scripts/start.sh --chat
mkdir -p .benchmark
docker compose exec -T app python -m evaluation.quality > .benchmark/quality.json
python3 evaluation/compare_quality.py .benchmark/quality.json
docker compose exec -T app python -m evaluation.quality --unseen > .benchmark/unseen.json
python3 evaluation/compare_quality.py .benchmark/unseen.json --baseline evaluation/unseen-results.json
docker compose exec -T app python -m evaluation.quality --verification > .benchmark/verification.json
python3 evaluation/compare_quality.py .benchmark/verification.json --baseline evaluation/verification-results.json
```

The runner writes progress to stderr and JSON to stdout. It downloads a bounded archive for every revision and uses the product parser, symbol context and answer function. It skips database storage, HTTP transport, conversation history and broad semantic search. Timings measure context selection and answering after parsing. The local configuration uses Qwen2.5-3B-Instruct Q4_K_M with temperature zero. Use the supplied Compose stack and weights. The model label describes that configuration and does not detect a substituted model.

The runner exits unsuccessfully if the expected model is unavailable and records fallback responses as failed attempts. The comparator rejects missing, duplicate or incompatible attempts and exits unsuccessfully when any question loses passes. Keep the rubric fixed during comparisons, including forbidden patterns. Repeat noisy runs and read the affected answers before drawing conclusions. A quick run with `python -m evaluation.quality --repeats 1` has different attempt counts and needs its own baseline.

## Scoring and limitations

- For each required detail, a matching phrase and a numbered reference must occur on the same line. Its cited range must contain the labeled source line in the correct file. The grader checks the URL, commit, line bounds and snippet against the downloaded source. It counts distinct referenced indices per response. It excludes the deterministic call appendix when scoring model text.
- An answer passes only if every required detail passes, all used references validate, the strategy matches and no listed contradiction matches. Abstentions require the standard insufficient-evidence response and no citations.
- A valid range can accompany a misinterpreted branch. A good paraphrase can miss a required term. The grader can flag the phrase “raises an OSError” even when the sentence correctly attributes it to a helper whose exception is caught. We kept the checks fixed for comparability.
- The original and four-repository retest sets informed development. The separate final JavaScript check is tiny. All use hand-written symbol questions. Repeated generations can be nearly identical, and runtime depends on queueing at the local model. These results cannot establish accuracy on whole-project summaries, unfamiliar frameworks or arbitrary questions.
- [Offline integration tests](../tests/test_framework.py) also cover JSX handlers, mounted Express routers, FastAPI, ambiguous matches and unsupported requests. The [retrieval benchmark](README.md) measures ranking on a separate Python dataset.
