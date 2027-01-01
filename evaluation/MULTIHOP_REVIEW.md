# Multi-hop evaluation for 0.18.0

## What changed

[Call traversal](../repograph/walk.py) prefers explicitly named class members, uses resolved graph edges, and links the caller site and selected downstream outcomes to source. Named routes search up to five edges. General dependency walks are bounded to four levels and six edges. The app avoids treating nested function returns as outcomes of their enclosing function. This can omit relevant callbacks. When implementation evidence is available, behavior questions prefer it over fixtures, benchmarks and tests. The filter hides selected comment-only lines. It cannot establish which branches run at runtime.

## Six fixed model questions

The runner bypasses retrieval. I used the same public excerpts and generated request messages for Qwen2.5 3B Instruct, Qwen2.5 Coder 7B Instruct and six separate hosted Codex sessions, one per question. The hosted sessions read one request each without prior grades, other answers or repository browsing. They returned paragraph objects. No hosted API credential was configured. This was a manual hosted comparison, with different system instructions and decoding controls. It does not test production HTTPS service availability or speed.

The fixed model comparison used the 0.17 generation and rendering entry points before the new retrieval build. These routines are separate from the new traversal. One reviewer graded the retained sentences after the same render checks. Full requires a complete supported answer. Partial means useful but incomplete. Any material falsehood counts as wrong.

| Model | Full | Partial | Wrong | Median client time |
| --- | ---: | ---: | ---: | ---: |
| Qwen 3B | 0 | 4 | 2 | 10.25 s |
| Qwen Coder 7B | 1 | 3 | 2 | 33.35 s |
| Hosted Codex | 2 | 4 | 0 | Unmeasured |

The hosted drafts addressed all six behaviors, but four lost key details during verification. The two complete retained answers covered event dispatch and queued timer cancellation. The verifier dropped the HTTP status, one Unicode mode, retry eligibility and the cache removal step. This small development set cannot rank models generally. The default local 3B model remains active. It is faster here and requires no external inference account.

To repeat the local comparison from the project root, use the pinned GitHub snippets and the same model runner. Downloads may take time.

```sh
sh scripts/start.sh --chat
python3 evaluation/model_pair.py > /tmp/rg-3b.jsonl
sh scripts/start.sh --coder
python3 evaluation/model_pair.py > /tmp/rg-7b.jsonl
sh scripts/start.sh --chat
```

## Fresh repositories

The application, prompts and rubric were locked before inspecting the six initial projects. Click exceeded the 1,000-chunk limit and none of its five questions reached chat. Five original imports succeeded. I locked a supplemental set for Blinker before opening its source. No scored question was resubmitted. The local 3B configuration handled the full application run, including direct source and graph answers. Every successful snapshot reopened with identical inventory. Tinyspy reported a syntax warning on src/internal.ts and indexed that file as text only. Model training exposure is unknown.

| Sample | Full | Partial | Miss | Wrong | Unsupported premises rejected |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original successful imports | 9 | 7 | 1 | 3 | 5/5 |
| Blinker supplement | 2 | 2 | 0 | 0 | 1/1 |
| All completed cases | 11 | 9 | 1 | 3 | 6/6 |

A miss means the answer failed to address the question. The first four columns contain factual prompts only. All 67 citation locations checked out. A numeric marker check also flagged a code array index in the Tinyspy example. The checks for path and line validity are separate from the manual evidence review.

The six integration cases scored five partial and one wrong. The method-override answer found the header getter but missed how the request is updated. Blinker reached receiver selection but skipped the callback and result pairs. Boltons incorrectly put exit last even for nested containers. No integration answer was fully supported. The next priority is following callback registrations, state changes and value flow across helpers. Hold publication as a dependable multi-hop reasoning assistant.

After scoring, the demo check caught a symbol navigation regression. Direct explanation and call-list prompts now stay with the graph inspector. None of the frozen questions matched the changed routing rule. The scores are for the original frozen build.

[Completed cases](0.18-held-out.json) can now be used as regressions. The runner stops if GitHub HEAD has changed. Review the new revision before changing expected results.

```sh
python3 evaluation/repository_review.py --cases evaluation/0.18-held-out.json > /tmp/rg-018.jsonl
```
