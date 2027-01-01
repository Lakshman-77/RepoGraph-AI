# Interview walkthrough

Start with `sh scripts/start.sh` before screen sharing. The first run fetches the public demo and embedding model. Open [the app](http://127.0.0.1:8780/). Keep the default source mode enabled. The walkthrough requires no generative model.

## Pitch

“I built RepoGraph to answer a question I have before changing unfamiliar code. If I edit this method, which other functions and tests should I check? The app indexes one GitHub revision, combines semantic search with a static call graph, and shows the source behind each path.”

## One-minute demonstration

| Time | Action | Point to make |
| --- | --- | --- |
| 0–10 s | Click **Open demo**. | ItsDangerous is a Python signing library. Every view is tied to commit `672971d`. |
| 10–20 s | Open **Code search**, search for `Serializer.loads`, expand the first result and choose **Open in graph**. | The index contains methods as well as functions. The source preview starts at line 328. |
| 20–35 s | Click **Explain method** and follow **[1]**. | The [retry loop](https://github.com/pallets/itsdangerous/blob/672971d66a2ef9f85151e53283113f33d642dabd/src/itsdangerous/serializer.py#L337-L343) tries the next signer on a bad signature and raises the last error if all fail. |
| 35–50 s | Return to the app and select **View loads in graph → Analyze impact**. | With tests included, there are seven direct and five indirect callers in three files. This is a review list. Static analysis cannot predict which callers will break. |
| 50–60 s | Open **Evaluation**. | Explain why the app reports search and answer quality separately. |

## Technical discussion

**How is code indexed?** FastAPI resolves a public commit and a bounded worker parses source without executing it. Python AST and Tree-sitter produce symbols and call sites. PostgreSQL stores revision-specific metadata and pgvector stores MiniLM embeddings. The React workspace links ranked definitions to the graph and exact source lines.

**What failed during development?** A diagnostic found six expected methods in the graph that had no vectors. The index now merges graph definitions with the original functions. Rebuilding six known snapshots included all 529 available class and method definitions. Those were regression checks.

**How reliable is it?** In a separate [held-out review](../evaluation/INDEX_REVIEW.md), 17 of 18 code questions had a correct top-five result, and nine chat answers were complete. Twelve prompts named a symbol. Only two of six natural-language feature queries ranked the target first. These are measurements of v0.25. The v1.0 browser defaults to inspectable source evidence and identifies model drafts separately.

**What are the limits?** Dynamic dispatch can hide call paths. Repositories must fit the parser and chunk limits. Some file types support text search only. Verify important conclusions in the linked revision.

If the live environment is unavailable, use the saved [search](screenshots/search.png), [graph](screenshots/graph.png), [source](screenshots/assistant.png) and [impact](screenshots/impact.png) views.
