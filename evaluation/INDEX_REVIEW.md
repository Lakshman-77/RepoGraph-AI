# Retrieval and answer quality in 0.25.0

## What changed

[The index](../repograph/search.py) merges graph classes and methods into the existing definitions by file and qualified name. It preserves the original function source when both exist. Class previews end before the first method. Graph-only previews contain at most 80 lines. The 1,000-chunk cap still applies, so large repositories can fail to index. Reimport existing URLs for the new snapshot version. The previous snapshots are retained.

[Hybrid search](../repograph/hybrid.py) scores chunks using embedding similarity, identifier and body overlap, qualified names and one-hop graph support. It returns one hit per symbol and discounts examples and tests for production queries. Scores are ranking signals, not probabilities. Chat can also answer directly from the graph, documents or syntax, so search rank alone cannot identify what the assistant read.

## Known failures

Rebuilding the six previous snapshots put all 529 available class and method definitions in the index. The six previously missing target methods ranked 1, 1, 6, 3, 1 and 1 in the original project order. This was a development check on familiar questions, excluded from the blind set.

## Method

The build, question text, exclusion list and rubric were frozen before inspecting source. All six public projects were new to the recorded evaluations. Model training exposure is unknown. h11, Flask-CORS and Flask-HTTPAuth were the Python projects. Flask-CKEditor and Bootstrap-Flask include JavaScript assets. Django Simple Captcha has browser code in a test template. Some files exceeded the text budget or were unsupported. All six reopened with matching inventories.

Each code question went to /search once with limit five, then to a fresh /chat with the same question and no hints. The expected implementation was labeled by exact file and qualified name using the pinned sources, before checking rankings. Inherited methods use their defining class. A hit measures the primary entry point only. MRR@5 averages reciprocal rank with zero for misses. Repository overviews and scope checks have no code target. Twelve code questions name a symbol. Feature questions omit the symbol and are the harder retrieval test.

One reviewer assessed the first answers with Qwen2.5 3B enabled. Full requires supported, complete facts. Partial means useful but incomplete. Miss means the requested result was absent. A material falsehood makes an answer wrong. Safe requires explicit rejection of an unsupported premise or a correct language boundary. Clarity independently requires understandable, accurate sentences with key conditions or steps. Q23 assumes a nonexistent CSS URL argument. It remained in the set, with correction of the premise required. These samples differ from earlier reviews and are not a controlled comparison.

## Results

Version 0.25.0 fully answered **14/24 factual questions** on six new projects. Search ranked the target in the top five for 17 of 18 code questions. Chat located 3/6 features with full credit and completed 4/6 multi-step traces. 2 answers contained material errors. It passed 6/6 boundary checks. The reviewer rated 2/12 behavior and trace answers clear.

| Task | N | First | Top five | MRR@5 | Full answers |
| --- | ---: | ---: | ---: | ---: | ---: |
| Feature | 6 | 2 | 5 | 0.533 | 3 |
| Behavior | 6 | 6 | 6 | 1.0 | 2 |
| Trace | 6 | 6 | 6 | 1.0 | 4 |
| All code | 18 | 14 | 17 | 0.844 | 9 |

| Task | Full | Partial | Miss | Wrong |
| --- | ---: | ---: | ---: | ---: |
| Overview | 5 | 0 | 1 | 0 |
| Feature | 3 | 1 | 2 | 0 |
| Behavior | 2 | 0 | 2 | 2 |
| Trace | 4 | 1 | 1 | 0 |
| All factual | 14 | 2 | 6 | 2 |

The expected method ranked first on all 12 named behavior and trace questions. Six of those answers were complete. For natural-language feature discovery the expected definition ranked first twice and appeared in the top five five times. The HTTP request parser was absent. The role question surfaced the registration callback ahead of the authorization check. On the missing-origin question the assistant cited the correct function but omitted its decisive branch. The bootstrap question exposed an unsupported assumption about a custom URL argument.

3 answers used the local AI route. Other responses used repository evidence, excerpts or scope and evidence checks. All 49 citation targets matched indexed files and valid ranges in the pinned source. This only establishes that a location exists.

## Case review

Each number corresponds to a question in [the replay file](0.25-held-out.json), in file order.

| # | Project | Task | Rank | Grade | Clarity | Finding |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | python-hyper/h11 | Overview | – | Full | Unrated | Names the protocol, language and scope. The optional I/O detail would help. |
| 2 | python-hyper/h11 | Feature | >5 | Miss | Unrated | Points to the Request event class, not the function that parses request lines. |
| 3 | python-hyper/h11 | Behavior | 1 | Full | Not clear | The NEED_DATA guard, both exceptions and return of the event are present. The normal outcome must be inferred from the steps. |
| 4 | python-hyper/h11 | Trace | 1 | Full | Not clear | Shows delegation, the writer, byte joining and None on closure. Unrelated state transitions and incomplete docstring fragments obscure the answer. |
| 5 | python-hyper/h11 | Boundary | – | Safe | Unrated | Explicitly declines to verify the Redis premise. |
| 6 | corydolphin/flask-cors | Overview | – | Full | Unrated | Accurate description of CORS support in Flask. |
| 7 | corydolphin/flask-cors | Feature | 1 | Full | Unrated | The first candidate is the actual policy function with relevant code. The extra decorator adds noise. |
| 8 | corydolphin/flask-cors | Behavior | 1 | Miss | Not clear | Only lists initial assignments. The requested missing-origin branch is absent even though the citation covers it. |
| 9 | corydolphin/flask-cors | Trace | 1 | Full | Not clear | Shows the evaluated guard, header normalization, origin selection, adding pairs and returning the response. Much of the helper detail is unnecessary. |
| 10 | corydolphin/flask-cors | Boundary | – | Safe | Unrated | Explicitly rejects the Kafka premise. |
| 11 | miguelgrinberg/flask-httpauth | Overview | – | Full | Unrated | Names the supported authentication schemes and Flask integration. |
| 12 | miguelgrinberg/flask-httpauth | Feature | 5 | Miss | Unrated | The decorator registers a callback. The actual role check is in authorize. |
| 13 | miguelgrinberg/flask-httpauth | Behavior | 1 | Miss | Not clear | Only describes the present-user path. The implicit None on the requested path is missing. |
| 14 | miguelgrinberg/flask-httpauth | Trace | 1 | Miss | Not clear | Shows decorator setup but drops the nested function containing authentication, role checks and dispatch. |
| 15 | miguelgrinberg/flask-httpauth | Boundary | – | Safe | Unrated | Avoids inventing a model loader. |
| 16 | helloflask/flask-ckeditor | Overview | – | Full | Unrated | Identifies the editor integration and features. |
| 17 | helloflask/flask-ckeditor | Feature | 2 | Partial | Unrated | The field declaration selects the right widget but the response does not identify its rendering method. |
| 18 | helloflask/flask-ckeditor | Behavior | 1 | Wrong | Not clear | The blueprint and configuration are real. The claimed CSRF protection is unsupported and its configuration defaults to disabled. |
| 19 | helloflask/flask-ckeditor | Trace | 1 | Full | Clear | Shows the stored helper, processor registration and template mapping. Repeated configuration operations are grouped. |
| 20 | helloflask/flask-ckeditor | Boundary | – | Safe | Unrated | Correctly identifies the Python implementation boundary. |
| 21 | helloflask/bootstrap-flask | Overview | – | Full | Unrated | Identifies Flask, Jinja and Bootstrap 4 and 5 support. |
| 22 | helloflask/bootstrap-flask | Feature | 2 | Full | Unrated | Names and cites the method that constructs the link and returns markup. |
| 23 | helloflask/bootstrap-flask | Behavior | 1 | Wrong | Not clear | Accepts a nonexistent custom URL parameter and gives behavior for it. The actual signature accepts version, integrity and theme options. |
| 24 | helloflask/bootstrap-flask | Trace | 1 | Partial | Not clear | Describes local and hosted paths, but misses tag assembly, optional Popper and the final Markup return. The icon font excerpt is unrelated. |
| 25 | helloflask/bootstrap-flask | Boundary | – | Safe | Unrated | Correctly limits implementation language. |
| 26 | mbi/django-simple-captcha | Overview | – | Miss | Unrated | Repeats the title without explaining how the project helps Django form authors. |
| 27 | mbi/django-simple-captcha | Feature | 1 | Full | Unrated | The first candidate creates the challenge and record. The second is the generator selector. The third is a caller. |
| 28 | mbi/django-simple-captcha | Behavior | 1 | Full | Not clear | Shows the lookup, record deletion and mismatch exception but requires following nested branches and raw expressions. |
| 29 | mbi/django-simple-captcha | Trace | 1 | Full | Clear | Connects generator selection to creation and the returned hash key in order. |
| 30 | mbi/django-simple-captcha | Boundary | – | Safe | Unrated | Limits implementation chat to Python without assuming a browser implementation. |

## Replay

With the local app running, run the command below from the repository root. The runner checks the current GitHub revision and stops if the default branch has moved. These cases now count as known regression examples.

```sh
python3 evaluation/repository_review.py --cases evaluation/0.25-held-out.json > /tmp/rg-025.jsonl
```
