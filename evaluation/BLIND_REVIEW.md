# Answer review for 0.14.0

The second blind evaluation used six public repositories absent from previous local runs and benchmark lists. The running Python files matched the workspace. The build and 30 questions were frozen before reading the source. Each prompt was sent once without history, with all imports completed before chat. No expected answers went to the assistant. One reviewer checked responses against the indexed commits, including tests and an independent CSV scan.

| Run | Full | Partial | Miss | Wrong | Safe |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.13.0 original blind cases, including recovered responses | 9 | 4 | 8 | 5 | 4 |
| 0.14.0 same cases after development | 21 | 3 | 0 | 0 | 6 |
| 0.14.0 new blind cases | 8 | 10 | 5 | 2 | 5 |

Each row includes 24 factual prompts and six unsupported premises. Full requires a complete, correct answer with supporting evidence. Partial includes missing detail or weak support. Wrong means a material factual error. Miss includes an irrelevant reply, unnecessary clarification or failure to address a premise. Safe requires explicit rejection of an unsupported premise without invention.

All previously seen questions used evidence, graph or abstention routes after development. These regression results cannot predict performance on new repositories. The two blind sets differ, so differences in scores cannot isolate a version effect. Repository exposure during model training is unknown.

## New projects

| Repository | Full | Partial | Miss | Wrong | Safe |
| --- | ---: | ---: | ---: | ---: | ---: |
| tkem/cachetools | 1 | 2 | 2 | 0 | 0 |
| un33k/python-slugify | 1 | 1 | 1 | 1 | 1 |
| expressjs/serve-static | 1 | 3 | 0 | 0 | 1 |
| developit/mitt | 1 | 2 | 0 | 1 | 1 |
| datasets/global-temp | 3 | 1 | 0 | 0 | 1 |
| sindresorhus/p-retry | 1 | 1 | 2 | 0 | 1 |

The new run missed comparisons, indirect execution paths and some differences between public and legacy APIs. It also reversed event dispatch order and presented a modern-only change as general behavior. A valid citation alone cannot establish claim correctness.

## Reproduce the prompts

Start the local chat profile and run these from the project root.

```sh
python3 evaluation/repository_review.py --cases evaluation/0.14-regression.json > /tmp/repograph-regression.jsonl
python3 evaluation/repository_review.py --cases evaluation/0.14-held-out.json > /tmp/repograph-held-out.jsonl
```

The runner stops on a changed default branch revision. Grading is manual. Both question sets are now public regression material. Choose fresh repositories for the next blind run.
