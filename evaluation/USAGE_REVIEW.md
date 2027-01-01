# Usage and behavior review · 1.0.7

The five misses from [the earlier review](PUBLIC_REVIEW.md) now have direct answers. On the final blind set, all four project summaries and all four definition questions passed. **None of eight usage or eight behavior questions passed.** Source links helped inspection, but the assistant often returned a trace or a symbol list when the question needed a conclusion.

| Question set | Engine | Full | Partial | Miss |
| --- | --- | ---: | ---: | ---: |
| Five targeted misses | 1.0.7 | 5 | 0 | 0 |
| First blind set | 1.0.6 | 6 | 1 | 17 |
| First blind set | Initial candidate | 7 | 1 | 16 |
| Same set after fixes | 1.0.7 | 16 | 1 | 7 |
| Final blind set | 1.0.6 | 7 | 0 | 17 |
| Final blind set | 1.0.7 | 8 | 0 | 16 |

## Method

One reviewer graded each response against source from the pinned GitHub archive. Each blind round used four projects absent from the prior evaluation records. The questions, rubric and Pyodide engine were hashed before import. Each question ran independently in the bundled Pages runtime under Node. Both versions used the same bytes from the public import service. No repository code was executed.

Full credit requires a correct, direct answer with relevant evidence and an example if requested. A partial answer states a correct finding but omits a material step. Wrong answers, unrelated examples, symbol lists and traces without an answer count as misses. The sets are small and deliberately emphasize difficult questions. They do not estimate accuracy for all GitHub repositories.

The first blind run exposed missed Python prompts inside documentation blocks, incorrect constructor selection and overloaded methods. Its replay is a regression result. No further tuning followed the final blind run. For reproduction, use the linked commits, exact prompts and the [Pages engine instructions](PUBLIC_REVIEW.md#method).

## What still fails

- **Setup and usage.** The assistant can extract an import, initialization and a call. It still struggles when the setup spans classes, async functions or separate examples.
- **Conditional behavior.** A trace can omit the guard that matters. [Signal.send](https://github.com/aio-libs/aiosignal/blob/ade57a430d2168e3b3f8a61cbd40e6a5c2aa0690/aiosignal/__init__.py#L44-L52) raises RuntimeError before freezing. The answer only listed sources.
- **Decorators.** The [email function](https://github.com/kvesteri/validators/blob/22786cc6e7283a0fa452c179797e447f798db9f0/src/validators/email.py#L11-L20) can return False internally. The [validator wrapper](https://github.com/kvesteri/validators/blob/22786cc6e7283a0fa452c179797e447f798db9f0/src/validators/utils.py#L76-L91) normally returns a ValidationError object on failure and can be configured to raise it. The response missed that public behavior.


## Targeted regression

### [tartley/colorama](https://github.com/tartley/colorama/tree/841634ed2a0da5d5ac2d867db533da8131266cb2) · `841634ed2a`

- **Full** · How do I print red text? Show an example.
- **Full** · What happens when I call just_fix_windows_console twice?

### [aio-libs/frozenlist](https://github.com/aio-libs/frozenlist/tree/d4e99f0ca4a01e1d75ad0aec9a095ff7ffcb1cda) · `d4e99f0ca4`

- **Full** · How do I freeze a list? Give me an example.
- **Full** · What happens if I append an item after freezing?

### [python-hyper/hpack](https://github.com/python-hyper/hpack/tree/5ecef77e7980b6a40e29813b87b261654fc19089) · `5ecef77e79`

- **Full** · How do I compress headers in Python?

## First blind run

### [jab/bidict](https://github.com/jab/bidict/tree/6e4b00f8457d0edee32d9520fe7ddf2fd3b9d31f) · `6e4b00f845`

- **Miss** · What does this project do?
- **Full** · Where is the bidict class defined?
- **Miss** · How do I create a bidict? Show an example.
- **Miss** · How can I look up a key by its value?
- **Miss** · What happens if I assign the same value to two different keys?
- **Miss** · If I change the inverse mapping, does the original change too?

### [aio-libs/yarl](https://github.com/aio-libs/yarl/tree/b262cbb805b5120e139fdb6675368bc2ac5c7a22) · `b262cbb805`

- **Full** · What does this repository do?
- **Miss** · Where is URL.with_query implemented?
- **Full** · How do I create a URL? Show an example.
- **Miss** · How can I add a query parameter without losing the existing ones?
- **Miss** · Does with_query modify the original URL?
- **Miss** · What happens if I pass None to with_query?

### [grantjenks/python-sortedcontainers](https://github.com/grantjenks/python-sortedcontainers/tree/3ac358631f58c1347f1d6d2d92784117db0f38ed) · `3ac358631f`

- **Full** · Explain the repo in brief
- **Full** · Where is SortedList.add implemented?
- **Miss** · How do I create a SortedList?
- **Miss** · How do I add a value to a sorted list? Show an example.
- **Miss** · What happens if I remove a value that is missing?
- **Miss** · What happens when I add a duplicate value to a SortedList?

### [jaraco/inflect](https://github.com/jaraco/inflect/tree/2084a52769175d8159474779f7cfa71f08f2f911) · `2084a52769`

- **Full** · What does this repository do?
- **Full** · Where is plural_noun defined?
- **Miss** · How do I pluralize a noun? Show an example.
- **Miss** · How do I use number_to_words in Python?
- **Partial** · What does singular_noun return if the word is already singular?
- **Miss** · What happens if I pass a count of one to plural?

## Replay after changes

### [jab/bidict](https://github.com/jab/bidict/tree/6e4b00f8457d0edee32d9520fe7ddf2fd3b9d31f) · `6e4b00f845`

- **Full** · What does this project do?
- **Full** · Where is the bidict class defined?
- **Full** · How do I create a bidict? Show an example.
- **Miss** · How can I look up a key by its value?
- **Miss** · What happens if I assign the same value to two different keys?
- **Miss** · If I change the inverse mapping, does the original change too?

### [aio-libs/yarl](https://github.com/aio-libs/yarl/tree/b262cbb805b5120e139fdb6675368bc2ac5c7a22) · `b262cbb805`

- **Full** · What does this repository do?
- **Full** · Where is URL.with_query implemented?
- **Full** · How do I create a URL? Show an example.
- **Miss** · How can I add a query parameter without losing the existing ones?
- **Full** · Does with_query modify the original URL?
- **Full** · What happens if I pass None to with_query?

### [grantjenks/python-sortedcontainers](https://github.com/grantjenks/python-sortedcontainers/tree/3ac358631f58c1347f1d6d2d92784117db0f38ed) · `3ac358631f`

- **Full** · Explain the repo in brief
- **Full** · Where is SortedList.add implemented?
- **Full** · How do I create a SortedList?
- **Miss** · How do I add a value to a sorted list? Show an example.
- **Miss** · What happens if I remove a value that is missing?
- **Miss** · What happens when I add a duplicate value to a SortedList?

### [jaraco/inflect](https://github.com/jaraco/inflect/tree/2084a52769175d8159474779f7cfa71f08f2f911) · `2084a52769`

- **Full** · What does this repository do?
- **Full** · Where is plural_noun defined?
- **Full** · How do I pluralize a noun? Show an example.
- **Full** · How do I use number_to_words in Python?
- **Partial** · What does singular_noun return if the word is already singular?
- **Full** · What happens if I pass a count of one to plural?

## Final blind run

### [marshmallow-code/marshmallow](https://github.com/marshmallow-code/marshmallow/tree/af53a62edab7ae500662c3fcd0d624c8cb1dbfca) · `af53a62eda`

- **Full** · What does this repository do?
- **Full** · Where is Schema.load implemented?
- **Miss** · How do I serialize an object? Give me an example.
- **Miss** · How do I load data with a schema?
- **Miss** · What happens if I pass unknown fields to load?
- **Miss** · Does dump validate the data before serializing it?

### [pytransitions/transitions](https://github.com/pytransitions/transitions/tree/bd42b38f3627e6bca7274fb4d9af2e105f75da7c) · `bd42b38f36`

- **Full** · Explain this repo in brief
- **Full** · Where is Machine.add_transition defined?
- **Miss** · How do I create a Machine? Show an example.
- **Miss** · How do I add a transition between states?
- **Miss** · What happens when I trigger an invalid transition?
- **Miss** · If a condition fails, does the state change?

### [aio-libs/aiosignal](https://github.com/aio-libs/aiosignal/tree/ade57a430d2168e3b3f8a61cbd40e6a5c2aa0690) · `ade57a430d`

- **Full** · What does this project do?
- **Full** · Where is Signal.send implemented?
- **Miss** · How do I create a Signal? Show an example.
- **Miss** · How can I register a callback?
- **Miss** · What happens if I call send before freezing the signal?
- **Miss** · If one callback raises an exception, do later callbacks still run?

### [kvesteri/validators](https://github.com/kvesteri/validators/tree/22786cc6e7283a0fa452c179797e447f798db9f0) · `22786cc6e7`

- **Full** · What is this repository about?
- **Full** · Where is the email validator defined?
- **Miss** · How do I validate an email address? Show an example.
- **Miss** · How do I check an IPv4 address?
- **Miss** · What does email return if the input is invalid?
- **Miss** · What happens when the URL validator receives an empty string?
