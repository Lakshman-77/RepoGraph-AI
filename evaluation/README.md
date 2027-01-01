# How well does RepoGraph retrieve code?

On 36 hand-written Python questions, automatic routing put a labeled function first 33 times. All three misses were conceptual lookups. The other 24 questions named a symbol, a setting favorable to exact matching and static analysis.

| Strategy | Hit@1 | Mean Recall@5 | MRR@5 | Median | p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Vector search | 47.2% | 77.3% | 0.655 | 7.95 ms | 8.58 ms |
| Graph expansion | 41.7% | 94.4% | 0.664 | 9.78 ms | 10.56 ms |
| Automatic routing | 91.7% | 100% | 0.951 | 5.75 ms | 11.93 ms |

These are warmed, single-client, in-process retrieval measurements. Automatic routing had the fastest median and the slowest p95. Definition lookups can skip embeddings. Impact queries use both similarity ranking and graph traversal.

## Data and split

Each repository contributes two definition questions, four concept questions, four dependency questions and two change-impact questions. [Question labels](questions.py) refer to top-level Python functions. Calls through class methods, runtime dispatch and external libraries are outside the scope of the labels. Direct calls use one hop. Other graph questions allow two hops.

| Pinned source | Functions | Chunks | Router Hit@1 | Role |
| --- | ---: | ---: | ---: | --- |
| [Requests](https://github.com/psf/requests/tree/76dfda3dbbe33933fa68700320ad889a3b97aa6a) | 140 | 220 | 12/12 | Development |
| [python-dotenv](https://github.com/theskumar/python-dotenv/tree/4fbc6ff07215367ece731006855e732d1405992c) | 139 | 179 | 10/12 | Development |
| [Tomli](https://github.com/hukkin/tomli/tree/43a86ade8b795c6ef9b4ec53372a607cd1ed426f) | 40 | 70 | 11/12 | Post-tuning check |

The [initial development run](before.json) exposed missed dependency phrases and false impact matches for negated side effects. Revised routing rules raised Hit@1 from 18/24 to 22/24 and mean Recall@5 from 79.2% to 100% on the same two projects. Tomli was inspected to design labels before tuning, but its results were first measured after those changes. This small, authored set is not a blind test or a prediction of performance on arbitrary codebases.

## What went wrong

- For finding configuration files in parent directories, a test helper ranked above [find_dotenv](https://github.com/theskumar/python-dotenv/blob/4fbc6ff07215367ece731006855e732d1405992c/src/dotenv/main.py#L376), which ranked fourth.
- For reading a dictionary without modifying the environment, load_dotenv ranked above [dotenv_values](https://github.com/theskumar/python-dotenv/blob/4fbc6ff07215367ece731006855e732d1405992c/src/dotenv/main.py#L482). The distinction matters because of side effects.
- For building a timezone, a datetime parser ranked above the [cached_tz helper](https://github.com/hukkin/tomli/blob/43a86ade8b795c6ef9b4ec53372a607cd1ed426f/src/tomli/_re.py#L99) it calls.

Full recall means the labeled functions appeared somewhere in the first five results. It says nothing about the relevance of the other results. The benchmark does not score generated prose, edge correctness or unanswerable requests.

## Reproduce

Use the Python 3.12 environment, search dependencies and running database in the [setup instructions](../README.md). From the project root, run the following with the database otherwise idle.

```sh
.venv/bin/python -m evaluation.prepare
.venv/bin/python -m evaluation.benchmark --output .benchmark/run.json
.venv/bin/python -m unittest discover -s tests
```

Preparation fetches pinned ZIPs into the ignored .benchmark directory, verifies label membership and indexes snapshots. The benchmark calls FastAPI through ASGI without a running HTTP server. It warms each strategy on one question per repository, rotates the order of strategies, checks that rankings agree across three repetitions and records 324 timed requests. Median and nearest-rank p95 pool the individual request times. Hardware, model runtime and cache state affect latency.

The [raw results](benchmark-results.json) include ranked names, snapshot IDs, group breakdowns and timings. All three endpoints receive the same question, snapshot and limit of five. Vector search returns chunks and may repeat a function. Graph expansion uses the default bidirectional mode and puts the seed first, which disadvantages it when the answer is a caller. Automatic routing can infer direction and omit the seed. This compares endpoint behavior, not an isolated graph algorithm.

Hit@1 counts a labeled first result. Recall@5 averages the fraction of distinct expected functions present per question. MRR@5 averages the reciprocal rank of the first relevant hit, counting misses as zero. The runner checked 460 result occurrences in the first repetition against the original ZIPs for snippet text, line range and commit URL. Repeats and shared functions mean these are not 460 unique citations.

To refresh the dashboard after reviewing a new run, write the results to evaluation/benchmark-results.json and rebuild the frontend. The original 13-question itsdangerous experiment remains in routing-results.json for historical comparison.
