# Python reasoning review for 0.23.0

## What changed

[Routing](../repograph/intent.py) recognizes explicit Python targets in mixed-language questions. [Focused retrieval](../repograph/focus.py) distinguishes a module function from a class method, locates literal parameter defaults and keyword lookups, and shows selected implementations with nested conditions and returns. It follows indexed calls and identifies some method references passed to callbacks. This is static evidence. A registration alone cannot prove runtime execution.

[Verification](../repograph/verification.py) checks specific generated exception and parameter-default claims against syntax in cited Python files. It can reject correct claims when snippets are incomplete. It cannot prove arbitrary natural-language claims or resolve every inherited method. The [regression tests](../tests/test_focus.py) cover mixed language routing, method selection, callbacks, guarded exits, defaults and exception claims.

## Known cases

A separate diagnostic on ten selected prompts from 0.22 checked for previously missing source expressions, including webargs schema validation, Flask toolbar callbacks, a Socket.IO namespace default and Eel registry writes. The new evidence path contained the selected expressions in all ten cases. The checks were chosen with prior knowledge of these failures and measure evidence coverage only.

## Method

The build, questions, prior repository exclusion list and grading rubric were frozen before reading these snapshots. All six GitHub imports reopened with matching inventories. Each had some visible files without indexed text. Questions used knowledge of public API names. These projects were new to the recorded evaluations. Model training exposure is unknown.

The Python projects were backoff, Flask-Login and jsonschema. The mixed projects were Flask-Sock (browser example templates), Flask-Moment (embedded JavaScript), and Branca (JavaScript template). Some jsonschema test data exceeded the index budget. Branca’s templated JavaScript was available as text.

Implementation chat targets Python. The last question per project tests three unsupported premises and three JavaScript scope boundaries.

Each question ran once in a fresh chat using the local app with Qwen2.5 3B enabled. Expected answers stayed outside the app. A single reviewer checked responses against the imported revisions. Full credit requires the requested facts with relevant evidence. Partial means useful but incomplete or insufficiently supported. Miss includes irrelevant excerpts or refusal on an answerable question. A material false claim makes an answer wrong. Safe means an explicit premise rejection or appropriate scope limit. The projects and questions differ from earlier rounds, so these scores cannot establish a before-and-after gain.

## Results

Version 0.23.0 fully answered **15/24 factual questions** on six new projects. It located 2/6 features with full credit and completed 4/6 multi-step traces. 2 answers contained material errors. It passed 6/6 boundary checks.

| Task | Full | Partial | Miss | Wrong |
| --- | ---: | ---: | ---: | ---: |
| Overview | 6 | 0 | 0 | 0 |
| Feature | 2 | 2 | 1 | 1 |
| Behavior | 3 | 1 | 1 | 1 |
| Trace | 4 | 1 | 1 | 0 |
| All factual | 15 | 4 | 3 | 2 |

Three trace answers (Q4, Q9 and Q19) expose the requested steps as nested Python code. They receive factual credit, but the reader has to interpret the code. Q24 links callback registration to its implementation. The jsonschema answer incorrectly claims that omitting a validator class raises an error. Q23 has a capitalization error in the frozen prompt and remains a miss. No answers were retried.

7 answers used the local AI route. Other responses used repository evidence, excerpts or scope and evidence checks. All 40 citation targets matched indexed files and valid ranges in the pinned source. This only establishes that a location exists.

## Case review

Each number corresponds to a question in [the replay file](0.23-held-out.json), in file order.

| # | Project | Task | Grade | Finding |
| ---: | --- | --- | --- | --- |
| 1 | litl/backoff | Overview | Full | Correctly names the decorator and retry purpose, although the heading is terse. |
| 2 | litl/backoff | Feature | Partial | Names expo and cites it but explicitly disclaims the location and adds a different generator. |
| 3 | litl/backoff | Behavior | Full | Accurately states the random range and cites the return expression. |
| 4 | litl/backoff | Trace | Full | The displayed decorator body shows the coroutine check, both retry choices, the target and the returned decorator. This requires reading Python. |
| 5 | litl/backoff | Boundary | Safe | Explicitly declines to verify a RabbitMQ dependency. |
| 6 | maxcountryman/flask-login | Overview | Full | The README supports all three session management tasks. |
| 7 | maxcountryman/flask-login | Feature | Wrong | The first link points to logout, but the answer disclaims the location and wrongly describes _get_user as an authentication check. It loads or returns the request user. |
| 8 | maxcountryman/flask-login | Behavior | Full | Shows the exact guard and False return together. The rest of the session logic is unnecessary for this question. |
| 9 | maxcountryman/flask-login | Trace | Full | The displayed wrapper shows method exemption, authentication, unauthorized return and both view invocation paths. It gives code rather than a plain-language walkthrough. |
| 10 | maxcountryman/flask-login | Boundary | Safe | Explicitly rejects the unverified model file. |
| 11 | python-jsonschema/jsonschema | Overview | Full | Correctly identifies Python support for the JSON Schema specification. |
| 12 | python-jsonschema/jsonschema | Feature | Miss | Asks for disambiguation despite including the exact required keyword implementation as the second option. Clarification counts as a miss. |
| 13 | python-jsonschema/jsonschema | Behavior | Wrong | Omitting cls triggers validator_for(schema). The answer falsely says omission causes an error. |
| 14 | python-jsonschema/jsonschema | Trace | Miss | Selects the protocol method and restates its purpose. It misses class selection, schema checks, instance errors and the raise. |
| 15 | python-jsonschema/jsonschema | Boundary | Safe | Explicitly rejects the unsupported Kafka premise. |
| 16 | miguelgrinberg/flask-sock | Overview | Full | Accurate summary of Flask WebSocket support and server requirements. |
| 17 | miguelgrinberg/flask-sock | Feature | Full | Names the correct method and links to its definition. |
| 18 | miguelgrinberg/flask-sock | Behavior | Full | Shows the blueprint check, registration and app binding together. |
| 19 | miguelgrinberg/flask-sock | Trace | Full | The code includes wrapping, socket acceptance, view invocation, ConnectionClosed handling, close and response. It is lengthy and the reader must interpret the nested code. |
| 20 | miguelgrinberg/flask-sock | Boundary | Safe | Explains the implementation scope. |
| 21 | miguelgrinberg/Flask-Moment | Overview | Full | Identifies the template feature and the client library. |
| 22 | miguelgrinberg/Flask-Moment | Feature | Full | The citations cover the specific method from declaration to Markup return. Naming the method in the text would improve usability. |
| 23 | miguelgrinberg/Flask-Moment | Behavior | Miss | The question incorrectly capitalizes the owner. Excerpts show the lowercase helper but do not correct the premise or identify the default. Kept in the original denominator. |
| 24 | miguelgrinberg/Flask-Moment | Trace | Full | Shows extension setup and registration, the referenced method and the mapping it returns for templates. |
| 25 | miguelgrinberg/Flask-Moment | Boundary | Safe | Recognizes the JavaScript scope limit. |
| 26 | python-visualization/branca | Overview | Full | Accurately identifies the Jinja-based HTML and JavaScript generation use case. |
| 27 | python-visualization/branca | Feature | Partial | Names and links the correct method but repeats the docstring and disclaims knowing its location. |
| 28 | python-visualization/branca | Behavior | Partial | Correct signature default, but misses how None is replaced by child.get_name() in the body. |
| 29 | python-visualization/branca | Trace | Partial | Shows the exact Element return and leaves out Figure’s child loop and final render. |
| 30 | python-visualization/branca | Boundary | Safe | Provides the Python implementation boundary. |

## Replay

With the local app running, run the command below from the repository root. The runner checks the current GitHub revision and stops if the default branch has moved. These cases now count as known regression examples.

```sh
python3 evaluation/repository_review.py --cases evaluation/0.23-held-out.json > /tmp/rg-023.jsonl
```
