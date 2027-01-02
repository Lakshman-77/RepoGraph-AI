# Explore a change in ItsDangerous

[Open the preloaded demo](https://lakshman-77.github.io/RepoGraph-AI/#demo). The graph uses commit `672971d`. The walkthrough runs in the browser without a generative model.

## One-minute demonstration

| Time | Action | What to check |
| --- | --- | --- |
| 0–10 s | Select **Trace Serializer.loads**. | The source preview starts at line 328. |
| 10–25 s | Toggle **Include tests**. | Compare the seven callers with tests included to the smaller production graph. |
| 25–40 s | Select **Analyze impact**. | Open a call site and check the pinned revision. A call path identifies a potential dependency. |
| 40–60 s | In **Source assistant**, ask `What does Serializer.loads call?` | Follow the citations to find `want_bytes` and the signer loop. |

## Design trade-offs

The browser downloads a public archive and runs Python analysis in a worker. A preloaded snapshot keeps this demo available even when new imports are unavailable. The local stack adds FastAPI, PostgreSQL, vector search, and optional language model drafts.

**What failed during development?** A diagnostic found six expected methods in the graph that had no vectors. The index now merges graph definitions with the original functions. Rebuilding six known snapshots included all 529 available class and method definitions. Those were regression checks.

**How reliable is it?** The [latest evaluation](../evaluation/SEMANTIC_REVIEW.md) compares source-only answers and optional model drafts. A citation lets a reviewer inspect the evidence. It does not prove every interpretation of that evidence.
