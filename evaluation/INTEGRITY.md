# 0.19.1 regression review

RepoGraph is suitable for demonstrating code navigation on a local workspace. Verify generated claims against the linked code, especially when an answer crosses a callback or a conditional exit.

## Checks on known failures

I replayed the eight local AI responses from the [blind review](FLOW_REVIEW.md) with their original citations. This replay reconstructed paragraphs from the displayed text. The new verifier removed the specific misleading statements flagged in five responses. In one case it removed all generated sentences. Separately, the same 18 saved model drafts from the previous verification exercise rendered unchanged from 0.19.0.

I then asked the live local app the same eight questions once each with Qwen2.5 3B and the same snapshots. The eight were selected because the previous run routed them to local AI. These are regression examples. They cannot estimate accuracy on new projects. The [recorded answers](0.19.1-retest.json) include the questions, revisions and source links.

| Case from the 30-question run | What happened in the live retest |
| --- | --- |
| 3 · retry exhaustion | Fell back to excerpts. No explanation of the final raise. |
| 4 · argument forwarding | Omitted partial application and the return path. Misspelled fkwargs. |
| 14 · directory formatting | Fell back to excerpts. The earlier answer had at least described filtering. |
| 18 · response status | Correctly described the below-400 fallback. Omitted earlier assignments. |
| 19 · custom logging | Missed the deferred callback and described the default logger. |
| 23 · already aborted signal | Correctly described immediate rejection with AbortError. |
| 28 · validation failure | Correctly named ArgumentError. The cited excerpts give indirect evidence. |
| 29 · custom validation | The string explanation remains ambiguous. The shown custom callback throws, its wrapper produces a string, and the caller sees an exception. |

For case 18 the corrected reference records the actual assignment order. A truthy err.status overrides a prior err.statusCode assignment. The original response remains wrong because absence of err.status alone does not imply a 500.

## Limits and reproduction

[Paired tests](../tests/test_answer_integrity.py) check both rejection and retention. The checks recognize specific source patterns. For example, callback exclusion looks for an already-set property, a direct exit and a subsequent arrow callback assignment in overlapping excerpts. Other forms can escape detection. Filtering can also discard useful prose.

All six GitHub URLs imported directly and reopened with matching workspace data during the retest. The previous HTTP 429 failures remain part of the original report. The final demo routing patch followed the eight-question run and only affects direct explanation commands. The browser walkthrough confirmed that Explain method opens the pinned retry-loop evidence, links back to the selected graph node and reaches impact analysis.

Run the checks from the source root with development dependencies installed and the local chat stack running.

```sh
python3 -m unittest discover -s tests
npm test --prefix web
npm run build --prefix web
python3 scripts/smoke.py --demo --chat
python3 scripts/smoke.py --repository https://github.com/invl/retry
```
