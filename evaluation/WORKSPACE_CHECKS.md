# Workspace chat checks for 0.21.0

## Summary routing

The saved local collection had 61 public repository snapshots with 23,777 indexed sections. Each of 12 English overview prompts was sent through the chat preparation function for every snapshot. All 732 combinations returned a README reference pinned to the expected revision. This checks routing and citation selection. It does not measure whether the selected paragraph is informative, whether the assistant can handle arbitrary questions, or whether a generated answer is correct. The prompts are repeated development checks.

## Retrieval without hand-written labels

For each parseable Python function or method preview, remove the leading docstring and encode up to 460 characters of the remaining source with the existing MiniLM encoder. Use the first docstring line as a query, rejecting short lines, duplicate queries in a repository and verbatim matches in the remaining code. Keep projects with at least ten candidate definitions and one eligible query. Rank by cosine similarity within each project.

| Metric | Result |
| --- | ---: |
| Eligible repositories | 20 |
| Candidate definitions | 6,431 |
| Automatically paired queries | 1,552 |
| Originating definition ranked first | 548 (35.3%) |
| Originating definition in first five | 983 (63.3%) |

These [results](workspace-results.json) measure the frozen encoder in isolation. The assistant also uses syntax, lexical matching and document evidence. A docstring may mention the symbol name or describe several equivalent implementations. Exact target ranking can therefore be easier or harder than a user's real question. The exercise involved no training, parameter changes or hosted data transfer. It is separate from earlier manual retrieval and blind answer evaluations.

## Reproduce

With the Docker stack running and projects already indexed, run the following from the project root. Each JSON line gives local repository identifiers, section counts, missed summary prompt indices and optional retrieval counts. Results depend on which revisions are present. Keep output private if repository identifiers are sensitive.

```sh
docker compose exec -T app python - < evaluation/workspace_checks.py > /tmp/repograph-workspaces.jsonl
```

## Manual checks

In Fertility-Prediction-ML the previously failing prompt “explain the repo in brief” returned the overview and notebook references. The Random Forest lookup found a constructor call in cell 6. The report summary used the abstract on page 2. The raw CSV question showed the header and dimensions without exposing row contents. The mixed Java and Python simulator located a Python test helper while declining Java implementation questions. A TypeScript library provided a README summary and the expected scope notice for an implementation request.

Notebook cells are inspected as text and Python syntax, never executed. Language detection and static resolution can miss dynamic calls, notebook magic or cells using a different kernel. CSV summaries treat the first record as headers and do not support individual row lookup. PDF support requires extractable text. Archive limits still apply.
