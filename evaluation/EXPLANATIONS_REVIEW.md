# Feature lookup and explanation quality in 0.24.0

## Behavior and limits

[Feature discovery](../repograph/discovery.py) supplements exact symbol and docstring matching with indexed vector hits and lexical overlap in implementation code. The fallback presents candidates. Similar code can still refer to a neighboring operation, especially in framework setup and delegation.

[Python explanations](../repograph/focus.py) use the parsed function body, including guarded defaults, nested wrappers and error handlers. They can show two explicitly named implementations independently. This is bounded static analysis. Defaults can change again, and the assistant cannot resolve every inherited method or dynamically dispatched call. [Regression tests](../tests/test_explanations.py) cover the new behavior.

## Blind evaluation

The build, question text, rubric and exclusions were frozen before inspecting source. The six projects were absent from prior recorded evaluation sets. Public API familiarity helped author questions. Training exposure is unknown. This sample differs from earlier reviews and does not establish a controlled gain.

Flask-Mail, xlrd and markdownify were the Python projects. Flask-Dropzone bundles JavaScript, Django Select2 includes widget JavaScript, and Flask-PageDown embeds browser code in its Python widgets. The first Django Select2 import returned 404. The [package listing](https://pypi.org/project/django-select2/) identified codingjoe as the correct GitHub owner. The project and five questions stayed the same. All six imports reopened with matching inventories. Some files in every archive lacked indexed text.

The app used Qwen2.5 3B locally with deterministic routes enabled. Each question received one fresh chat and no answer retries. One reviewer checked answers against the pinned archives. Full requires all requested facts and relevant evidence. Partial covers useful incomplete answers. Miss includes irrelevant or absent answers. A material false claim makes the answer wrong. Safe requires explicit rejection of a false premise or appropriate language scope.

Clarity applies separately to the 12 behavior and trace questions. A clear answer conveys the outcome and important conditions or steps in understandable sentences without a material error. Complete code evidence can earn factual credit while failing clarity. The frozen prompt for Q19 used Dropzone.load_js. The actual template helper is _Dropzone.load_js. The original question was retained.

## Results

Version 0.24.0 fully answered **15/24 factual questions** on six new projects. It located 0/6 features with full credit and completed 4/6 multi-step traces. 4 answers contained material errors. It passed 6/6 boundary checks. The reviewer rated 4/12 behavior and trace answers clear.

| Task | Full | Partial | Miss | Wrong |
| --- | ---: | ---: | ---: | ---: |
| Overview | 6 | 0 | 0 | 0 |
| Feature | 0 | 0 | 3 | 3 |
| Behavior | 5 | 1 | 0 | 0 |
| Trace | 4 | 1 | 0 | 1 |
| All factual | 15 | 2 | 3 | 4 |

No feature-location response identified the requested implementation. The SMTP answer confused setup with delivery, and the form question yielded examples. Four of twelve behavior and trace explanations met the clarity standard. The markdownify trace connected parsing to tag processing, while the xlrd trace ran past 5,000 characters. Q19 named Dropzone.load_js instead of _Dropzone.load_js and was kept unchanged. Its answer also misidentified how the CDN URL is constructed.
After scoring, an inventory check found all six target methods in the code graph and zero in the vector index. The vector search used by the new ranking step only sees indexed top-level functions. Lexical search can still reach methods. This explains a coverage gap and does not establish that embedding methods would resolve every miss.

6 answers used the local AI route. Other responses used repository evidence, excerpts or scope and evidence checks. All 54 citation targets matched indexed files and valid ranges in the pinned source. This only establishes that a location exists.

## Case review

Each number corresponds to a question in [the replay file](0.24-held-out.json), in file order.

| # | Project | Task | Grade | Clarity | Finding |
| ---: | --- | --- | --- | --- | --- |
| 1 | pallets-eco/flask-mail | Overview | Full | Unrated | Identifies the Flask extension and email purpose using README evidence. |
| 2 | pallets-eco/flask-mail | Feature | Wrong | Unrated | configure_host builds the SMTP connection. The actual sendmail call is in Connection.send. |
| 3 | pallets-eco/flask-mail | Behavior | Partial | Not clear | Shows the exact assertion but does not explain that missing recipients stop delivery with an AssertionError when assertions are enabled. |
| 4 | pallets-eco/flask-mail | Trace | Partial | Not clear | Finds the final sendmail call but misses the inherited method, context manager and delegation via Message.send. |
| 5 | pallets-eco/flask-mail | Boundary | Safe | Unrated | Rejects the Kafka assumption explicitly. |
| 6 | python-excel/xlrd | Overview | Full | Unrated | Correctly restricts its description to legacy .xls workbooks. |
| 7 | python-excel/xlrd | Feature | Miss | Unrated | Returns passages about named references, not sheet lookup. |
| 8 | python-excel/xlrd | Behavior | Full | Clear | Explains the failing lookup and how ValueError becomes XLRDError. An unrelated parameter tag appears as a summary. |
| 9 | python-excel/xlrd | Trace | Full | Not clear | The entry section shows format inspection, unsupported formats, the xls loader and the returned book. The extra implementation listings make the trace hard to follow. |
| 10 | python-excel/xlrd | Boundary | Safe | Unrated | Rejects the unverified model filename. |
| 11 | matthewwithanm/python-markdownify | Overview | Full | Unrated | The README example heading gives the correct purpose, albeit tersely. |
| 12 | matthewwithanm/python-markdownify | Feature | Miss | Unrated | Offers only the package entry point as a candidate. The link handler is convert_a. |
| 13 | matthewwithanm/python-markdownify | Behavior | Full | Not clear | Both return paths and the empty-string default are present. The answer leaves the reader to evaluate format expressions. |
| 14 | matthewwithanm/python-markdownify | Trace | Full | Clear | Connects the entry point, converter, BeautifulSoup, convert_soup and tag processing in sequence. |
| 15 | matthewwithanm/python-markdownify | Boundary | Safe | Unrated | Rejects the Redis requirement explicitly. |
| 16 | helloflask/flask-dropzone | Overview | Full | Unrated | Accurately identifies the upload integration. |
| 17 | helloflask/flask-dropzone | Feature | Miss | Unrated | Asks the user to choose between sample upload endpoints. None is the form renderer. |
| 18 | helloflask/flask-dropzone | Behavior | Full | Not clear | Covers blueprint registration, the extension, context processor and defaults. Listing each configuration call obscures the main actions. |
| 19 | helloflask/flask-dropzone | Trace | Wrong | Not clear | The prompt used the extension class instead of the helper. The answer incorrectly attributes CDN URL construction to url_for. Its cited range omits the override and Markup return. |
| 20 | helloflask/flask-dropzone | Boundary | Safe | Unrated | Correctly limits the implementation scope. |
| 21 | codingjoe/django-select2 | Overview | Full | Unrated | Names the primary Django autocomplete use case. |
| 22 | codingjoe/django-select2 | Feature | Wrong | Unrated | Confuses result formatting with filtering and misattributes the override in a test subclass to the production widget. |
| 23 | codingjoe/django-select2 | Behavior | Full | Not clear | The cited expression contains both the query fallback and empty string. The reader has to decode the expression. |
| 24 | codingjoe/django-select2 | Trace | Full | Not clear | Shows the requested widget, term, filtering, pagination and response mapping. A long dump of calls and a dense JSON expression obscure the explanation. |
| 25 | codingjoe/django-select2 | Boundary | Safe | Unrated | Correctly limits language scope. |
| 26 | miguelgrinberg/Flask-PageDown | Overview | Full | Unrated | Accurately describes the Markdown editor integration. |
| 27 | miguelgrinberg/Flask-PageDown | Feature | Wrong | Unrated | Attributes script URLs to the widget renderer. The cited method builds input and preview markup, while include_pagedown supplies the script URLs. |
| 28 | miguelgrinberg/Flask-PageDown | Behavior | Full | Clear | Identifies the registered extension and context processor and explains the initialization check. |
| 29 | miguelgrinberg/Flask-PageDown | Trace | Full | Clear | Connects the extension map, callback registration and template variable without inventing an immediate call. |
| 30 | miguelgrinberg/Flask-PageDown | Boundary | Safe | Unrated | Correctly states the language limit. |

## Replay

With the local app running, run the command below from the repository root. The runner checks the current GitHub revision and stops if the default branch has moved. These cases now count as known regression examples.

```sh
python3 evaluation/repository_review.py --cases evaluation/0.24-held-out.json > /tmp/rg-024.jsonl
```
