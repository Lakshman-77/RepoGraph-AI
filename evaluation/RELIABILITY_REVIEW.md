# Reliability review for 0.16.0

## Method

The local app ran with the 3B chat model enabled. Before reading the source archives I checked the six projects against workspace and prior evaluation records, locked the Python sources, questions and grading rubric, then imported and reopened each snapshot. All six inventories matched. Each prompt went to the chat endpoint once without history or reference answers. RepoGraph could use its normal internal revision pass. I manually compared each response with a separate archive at the imported commit. One reviewer scored the run. Prior model exposure is unknown.

Use the [questions, revisions and reference answers](0.16-held-out.json) as regression cases now. The runner stops when HEAD changes. Review reference answers against the new revision before updating the file.

```sh
sh scripts/start.sh --chat
python3 evaluation/repository_review.py --cases evaluation/0.16-held-out.json > /tmp/repograph-v16.jsonl
```

## What the checks cover

- Direct branch answers require a recognized two-way definition in the selected excerpts. The analysis never runs repository code. Generated answers use additional rules for universal statements, negation, retry behavior and dependent clauses.
- The assistant can combine independently resolved questions, retain nearby documented output and flag some missing examples, results, comparisons, errors, order or locations. These checks use text patterns and can miss incomplete code.
- Named prerequisite checks run before installation advice. The check is limited to recognized technologies and indexed evidence. Missing evidence does not prove absence.

Five separate checks on previous questions recovered a JMESPath result, an anytree construction example, a compression setup call and a refusal of the unsupported PostgreSQL premise. The queue example still only constructed a queue. Replaying saved drafts also removed an orphaned “Otherwise” but discarded a useful “Then” sentence in another answer. These checks were excluded from the fresh scores.

## Results and release recommendation

Hold publication as a reliable reasoning assistant. Seven of 24 factual answers were complete and supported, seven were useful but incomplete, five missed the question and five contained a material falsehood. The assistant challenged all six unsupported premises. All 55 citation locations passed structural checks. Valid links do not establish that the answer follows from the cited text.

| Question group | Full | Partial | Miss | Wrong |
| --- | ---: | ---: | ---: | ---: |
| Overview and examples | 1 | 5 | 0 | 0 |
| Locations and test scripts | 6 | 0 | 0 | 0 |
| Reasoning and integration | 0 | 2 | 5 | 5 |

The local AI route delivered two partial answers and all five material errors. The routes handle different questions, so this is not a controlled model comparison. The ms answer confused a malformed string with a wrong input type. The p-timeout answer both accepted and rejected the same condition. The p-debounce answer described an opt-in queue as the default. Review conflicting outcomes across sentences, distinguish defaults from optional behavior, and check whether a cited helper actually performs the claimed operation. The 0.15 and 0.16 sets differ, so the scores do not measure a causal change in quality.
