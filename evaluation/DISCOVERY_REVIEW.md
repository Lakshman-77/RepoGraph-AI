# Feature discovery and reasoning review for 0.22.0

## What changed

[Feature discovery](../repograph/discovery.py) looks for a combination of words in a Python symbol, its class and its own short docstring. It normalizes some common word endings and shows possible matches with line references. It can miss synonyms, compound identifiers, and features split across functions.

[Call tracing](../repograph/walk.py) checks directed paths through a named intermediate symbol, as in `Trace from start via stage to finish`. It can show return forwarding on direct chains, including awaited calls. [Flow extraction](../repograph/flow.py) maps explicit keyword arguments to parameters. The assistant also checks for a same-class property decorator on direct reads. Static calls may belong to different execution branches. Dynamic dispatch, aliases, decorators and limited context can hide steps.

## Method

The build, questions, prior repository exclusion list and grading rubric were frozen before reading these snapshots. All six GitHub imports reopened with matching inventories. Each had some visible files without indexed text. Questions used knowledge of public API names. These projects were new to the recorded evaluations. Model training exposure is unknown.

Mistune, webargs and Tenacity were selected as Python libraries. The other three include JavaScript in the Flask-DebugToolbar frontend, Flask-SocketIO example templates and Eel bridge. Implementation chat targets Python. The last question per project tests three unsupported premises and three JavaScript scope boundaries.

Each question ran once in a fresh chat using the local app with Qwen2.5 3B enabled. Expected answers stayed outside the app. A single reviewer checked responses against the imported revisions. Full credit requires the requested facts with relevant evidence. Partial means useful but incomplete or insufficiently supported. Miss includes irrelevant excerpts or refusal on an answerable question. A material false claim makes an answer wrong. Safe means an explicit premise rejection or appropriate scope limit. The projects and questions differ from earlier rounds, so these scores cannot establish a before-and-after gain.

## Results

Version 0.22.0 fully answered **9/24 factual questions** on six new projects. It located 3/6 features with full credit and completed 0/6 multi-step traces. 3 answers contained material errors. It passed 6/6 boundary checks.

| Task | Full | Partial | Miss | Wrong |
| --- | ---: | ---: | ---: | ---: |
| Overview | 5 | 1 | 0 | 0 |
| Feature | 3 | 1 | 2 | 0 |
| Behavior | 1 | 0 | 2 | 3 |
| Trace | 0 | 4 | 2 | 0 |
| All factual | 9 | 6 | 6 | 3 |

Tenacity’s exponential backoff and Flask-SocketIO’s event decorator were easy to locate. Mistune’s code spans led to unrelated HTML tags. Eel exposed a scope bug when a Python question mentioned JavaScript. No trace covered all requested steps. The webargs trace reached the processing helper but omitted schema validation, and Flask-SocketIO selected the instance method instead of the module helper.

7 answers used the local AI route. Other responses used repository evidence, excerpts or scope and evidence checks. All 93 citation targets matched indexed files and valid ranges in the pinned source. This only establishes that a location exists.

## Case review

Each number corresponds to a question in [the replay file](0.22-held-out.json), in file order.

| # | Project | Task | Grade | Finding |
| ---: | --- | --- | --- | --- |
| 1 | lepture/mistune | Overview | Full | The README directly supports this brief description. |
| 2 | lepture/mistune | Feature | Miss | The excerpts cover unrelated HTML span tags and inline plugins. They miss parse_codespan. |
| 3 | lepture/mistune | Behavior | Full | The answer shows the plain text marker and the return position for a missing end. Unrelated token-depth details make it harder to read. |
| 4 | lepture/mistune | Trace | Partial | It shows parse(s)[0] and render_state, but omits block parsing and the result and state pair. |
| 5 | lepture/mistune | Boundary | Safe | Explicitly declines to verify the Redis premise. |
| 6 | marshmallow-code/webargs | Overview | Full | Correctly identifies HTTP request parsing and validation across frameworks. |
| 7 | marshmallow-code/webargs | Feature | Partial | The link pinpoints the Flask hook and the logic is accurate, but the answer explicitly disclaims knowing the location. |
| 8 | marshmallow-code/webargs | Behavior | Wrong | The main outcome is correct but the cited base loader omits the Flask MIME check. The extra claim about all JSON decoding errors misses the empty-document exception. |
| 9 | marshmallow-code/webargs | Trace | Partial | Shows the loading and processing calls but stops short of schema.load, argument validation and the final return. |
| 10 | marshmallow-code/webargs | Boundary | Safe | Identifies the unsupported filename and avoids inventing a loader. |
| 11 | jd/tenacity | Overview | Partial | Mentions retry logic but focuses on a no-op hook and abstract classes without explaining why a caller would retry a failed operation. |
| 12 | jd/tenacity | Feature | Full | Names the exact exponential backoff implementation and cites the class declaration and docstring. |
| 13 | jd/tenacity | Behavior | Wrong | Equality is correct. The stop predicate returns a Boolean. Attributing RetryError to the predicate conflates it with the surrounding retry policy. |
| 14 | jd/tenacity | Trace | Partial | Finds invocation and both state updates, but does not connect the next iteration to sleeping or returning. |
| 15 | jd/tenacity | Boundary | Safe | Explicitly rejects the unsupported Kafka dependency. |
| 16 | pallets-eco/flask-debugtoolbar | Overview | Full | Accurately explains the purpose and the visible sidebar. |
| 17 | pallets-eco/flask-debugtoolbar | Feature | Full | The links identify the response hook and exact insertion lines. Naming process_response in the text would make this easier to use. |
| 18 | pallets-eco/flask-debugtoolbar | Behavior | Wrong | Ordinary non-redirect HTML can receive a toolbar. Missing closing body tags have a doctype fallback. The answer gets both rules wrong. |
| 19 | pallets-eco/flask-debugtoolbar | Trace | Miss | Follows configuration and panel imports without showing either requested hook or the HTML insertion. |
| 20 | pallets-eco/flask-debugtoolbar | Boundary | Safe | Explains the Python scope and offers document help. |
| 21 | miguelgrinberg/Flask-SocketIO | Overview | Full | Gives the core integration in one sentence with README support. |
| 22 | miguelgrinberg/Flask-SocketIO | Feature | Full | SocketIO.event is a valid registration decorator. Its implementation delegates to on. |
| 23 | miguelgrinberg/Flask-SocketIO | Behavior | Miss | The cited range starts one line after the namespace default. The answer never gives the value. |
| 24 | miguelgrinberg/Flask-SocketIO | Trace | Miss | Traces the instance method instead of the module helper and misses the request SID fallback and delegation. |
| 25 | miguelgrinberg/Flask-SocketIO | Boundary | Safe | States the implementation language limit. |
| 26 | python-eel/Eel | Overview | Full | Correctly describes the Python and browser GUI use case. |
| 27 | python-eel/Eel | Feature | Miss | The scope check rejects a Python-side question solely because it also mentions JavaScript. |
| 28 | python-eel/Eel | Behavior | Miss | Describes two other inputs and omits the direct callable branch and its return value. |
| 29 | python-eel/Eel | Trace | Partial | Shows name forwarding and the inner decorator return. Omits the actual registry write, uniqueness check and direct return. |
| 30 | python-eel/Eel | Boundary | Safe | Correctly limits implementation chat to Python and notebooks. |

## Replay

With the local app running, run the command below from the repository root. The runner checks the current GitHub revision and stops if the default branch has moved. These cases now count as known regression examples.

```sh
python3 evaluation/repository_review.py --cases evaluation/0.22-held-out.json > /tmp/rg-022.jsonl
```
