# Verification and multi-hop review for 0.19.0

Hold publication as a reliable reasoning assistant. The app located all six requested symbols or test commands. It fully answered zero of twelve questions about behavior or multi-step execution.

## Changes and regression checks

[Flow extraction](../repograph/flow.py) and [call traversal](../repograph/walk.py) connect selected positional arguments with parameters, callbacks and uses of results in Python, JavaScript and TypeScript. On the known Blinker example the trace now includes the receiver invocation and collection of receiver/result pairs. Dynamic calls, ambiguous bindings and truncated functions can leave gaps. Read these as static observations.

[Verification](../repograph/verification.py) checks evidence for branch conditions and early exits, distinguishes numeric indexing from citations and restricts dependent statements to accepted conditions with matching citations. See [regression tests](../tests/test_flow.py).

I replayed 18 saved drafts from the [previous comparison](MULTIHOP_REVIEW.md) through verification. Of six hosted drafts, two retained complete explanations before the change and six after. The four recoveries covered Unicode, HTTP response completion, retry logic and iteration. These were development examples with no fresh inference or live hosted API call. A local 3B claim that a forwarded backend argument was unused still passed verification.

## First responses on unfamiliar projects

The build, question list and scoring rules were fixed before source inspection. Each project received five independent questions through the local app with Qwen2.5 3B enabled. I reviewed the first response against each pinned snapshot. No prompts were retried or replaced. The six repositories were invl/retry, pallets-eco/flask-sqlalchemy, expressjs/serve-index, expressjs/errorhandler, tinylibs/tinypool and sindresorhus/ow.

All six direct imports returned HTTP 429. I read each commit from the GitHub HEAD archive, downloaded the pinned archive, checked its commit identifier and supplied the archive to the workspace importer. I verified the reopened file lists and revisions before asking questions over HTTP. This bypassed remote metadata lookup. Direct link ingestion still needs a successful retest.

| Task | Full | Partial | Miss | Wrong |
| --- | ---: | ---: | ---: | ---: |
| Overview and example | 3 | 3 | 0 | 0 |
| Definition or configuration | 6 | 0 | 0 | 0 |
| Behavior | 0 | 1 | 1 | 4 |
| Multi-hop | 0 | 3 | 2 | 1 |
| Factual total | 9 | 7 | 3 | 5 |

Full requires every requested fact with relevant support. Partial gives useful incomplete evidence. Miss covers unrelated responses and abstentions. A material falsehood makes the response wrong even when other details are correct. All six unsupported premises were rejected, scored separately. All 48 citation locations were valid.

All five material errors occurred among the eight responses routed to local AI. For example, retry raises the final exception again, while the answer said it returns it. Tinypool rejects an already aborted task before queueing, while the answer added a removal step. The separate Tinypool trace stopped before dispatch and promise settlement. The routes received different tasks, so these figures cannot isolate model quality. One reviewer and six projects give limited coverage.

The next checks should distinguish raising from returning, reject events after an early exit and require evidence for the final requested outcome before presenting a trace as complete.

## Reuse as regression cases

The [questions and reference facts](0.19-held-out.json) are now known cases. With the app running and GitHub access available, run the following command and manually grade fresh responses. The runner checks revisions. The archive workaround is separate from this command.

```sh
python3 evaluation/repository_review.py --cases evaluation/0.19-held-out.json > /tmp/rg-019.jsonl
```
