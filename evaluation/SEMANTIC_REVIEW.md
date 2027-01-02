# Semantic retrieval and answer review

Three previously untested public projects supplied 12 independent questions. The browser build and local model ran on the same pinned archives. The local candidate provided more useful details but also produced two misleading explanations. The public demo defaults to source analysis.

| Run | Full | Partial | Miss |
| --- | ---: | ---: | ---: |
| Browser 1.0.7 | 3 | 0 | 9 |
| Browser 1.0.8 candidate | 3 | 0 | 9 |
| Local candidate with MiniLM and Qwen2.5-3B-Instruct Q4_K_M | 4 | 4 | 4 |

The local model ran for eight questions. In seven of those eight, the retrieved passages showed at least one requested fact. Only one of the eight got a fully supported answer. Three usage answers identified a relevant API but omitted a usable example. Four questions went directly to static analysis. The one additional full answer in this small sample does not establish a general improvement.

## Method

The question plan, rubric and engine were hashed before import. One reviewer checked each reply against the linked revision. Full credit requires a direct correct answer with relevant evidence and a usable example when requested. Partial credit requires a correct specific finding with a material omission. A wrong claim, unrelated answer or list of sources without a conclusion is a miss.

The browser test ran the Pages bundle under Pyodide in Node. The local test ran the retrieval and answer modules in Docker against the imported Python and document rows. It used the local llama.cpp service. This isolated test omits HTTP workspace indexing and UI latency. No chat history or repository code execution was used. The two browser runs received the same grades for all questions.

## Cases


### [python-semver/python-semver](https://github.com/python-semver/python-semver/tree/982606660ee2f908084d38e7db6b82398bc4f501) · `982606660e`

| Question | Browser | Local | Review |
| --- | --- | --- | --- |
| What does this repository do? | Miss | Miss | Selected a nested changelog README instead of the project description. |
| How do I parse a version string? Show an example. | Miss | Partial | Identified Version.parse but did not demonstrate a usable call. |
| What happens if I try to parse an invalid version string? | Miss | Partial | Correct exception type. The cited lines show a length check and omit the general malformed input branch. |
| Does bump_major change the original version object? | Miss | Miss | Claimed mutation despite the docstring saying that the original is untouched. |

### [jsonpickle/jsonpickle](https://github.com/jsonpickle/jsonpickle/tree/ac8b10a4f13c70e0d1d54784ed7f392847456150) · `ac8b10a4f1`

| Question | Browser | Local | Review |
| --- | --- | --- | --- |
| Where is Pickler.flatten defined? | Full | Full | Located Pickler.flatten at line 322. |
| How do I encode a Python object? Show an example. | Miss | Partial | Identified encode but omitted the requested example. |
| What happens if I set unpicklable to False? | Miss | Miss | The draft failed verification. No direct explanation of the option followed. |
| How does the encoder handle repeated references to the same object? | Miss | Miss | Generalized a special passthrough handler to the entire encoder. |

### [grantjenks/python-diskcache](https://github.com/grantjenks/python-diskcache/tree/17d309381f06554895dada348eda3465370568fd) · `17d309381f`

| Question | Browser | Local | Review |
| --- | --- | --- | --- |
| What does this project do? | Full | Full | Correctly described a disk-backed Python cache. |
| How do I store a key with an expiration time? Show an example. | Miss | Partial | Identified Cache.set and expire without a complete example. |
| What does Cache.get return when the key is missing? | Full | Full | Correctly reported that a missing key returns the supplied default. |
| What happens if I add a key that already exists? | Miss | Full | Correctly identified the unsuccessful insertion and False result for an existing live key. |

## Changes after scoring

The source checks accepted an incorrect mutation claim and an answer that treated a specialized handler as the default. After grading, additional guards rejected both saved drafts on replay. This is a regression check. The table retains the original blind results. The guards are heuristic and cannot prove arbitrary statements.

The local path uses a lexical shortlist, MiniLM reranking, caller and callee expansion and a bounded set of cited excerpts. The model selects evidence IDs. The application constructs links and extracts snippets from indexed text. Source-only mode skips generation.
