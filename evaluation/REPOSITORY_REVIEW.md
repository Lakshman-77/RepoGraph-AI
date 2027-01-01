# Repository evidence review

This local 0.13.0 regression exercise covers import, persistence, evidence selection, citation targets and refusals. It includes notebook projects, datasets, a Python library and a JavaScript library. These cases informed development. They cannot measure general accuracy or replace the separate [answer benchmark](QUALITY.md).

With the chat profile running on port 8780, run the following from the project root.

```sh
python3 evaluation/repository_review.py --cases evaluation/repository-retest.json > /tmp/repograph-review.jsonl
```

Use [the original 26 cases](repository-cases.json) by omitting the cases option. The [expanded set](repository-retest.json) contains all 41 questions, expected facts and reviewed commit IDs. The runner imports the current default branch and stops on revision drift. Inspect any changes before updating labels. Only the question and workspace identifier reach the chat endpoint. Reimporting can refresh a locally stored snapshot.

The runner checks the reopened inventory, marker bounds and citation URLs. Review the answers against the expected facts and the linked revision manually. A structurally valid citation can still be irrelevant. Document anchors use the displayed one-based page or cell in the pinned file.

| Repository | Indexed paths | Questions | Answers with sources | Unsupported premises declined |
| --- | ---: | ---: | ---: | ---: |
| Lakshman-77/Fertility-Prediction-ML | 21 | 21 | 19 | 2 |
| justmarkham/scikit-learn-videos | 13 | 5 | 4 | 1 |
| mwaskom/seaborn-data | 49 | 5 | 4 | 1 |
| sloria/TextBlob | 71 | 5 | 5 | 0 |
| sindresorhus/p-map | 10 | 5 | 5 | 0 |

The final run used 31 repository evidence answers, six symbol answers and four abstentions. A separate local check found all 84 cited locations in the reviewed archives. These counts describe how the system responded. No final case required free-form generation. A separate smoke check exercised the local model.

The first 16 questions repeat an earlier review of the fertility project. Its notebook outputs show three best test scores tied to two decimals, while the README gives a lower approximate range for SVM. Saved results are historical. The review did not train models, reproduce scores or validate prediction quality.

Three additional reasoning probes initially exposed a generic warning about comparing scores, an ambiguous method match, and an incorrect strict comparison in generated text. After changes the assistant cited split calls, followed a wrapper to its tokenizer and quoted the inclusive buffering condition. These questions are now regression cases. Remaining limitations include truncated passages, incomplete execution paths, format-specific heuristics, partial extraction and unsupported interpretations that can pass literal checks.
