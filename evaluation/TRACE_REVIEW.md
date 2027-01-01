# Trace quality review for 0.20

The local assistant fully answered 9 of 24 factual questions. It found every requested definition or test command. One of six multi-hop traces was complete. Hold publication as a dependable reasoning assistant.

## What changed before evaluation

When a symbol preview stops at 80 lines, [call traversal](../repograph/walk.py) can recover up to 320 lines from indexed source after checking the preview. It gives priority to named entry points, labels direct return forwarding and includes more branch outcomes. [Flow extraction](../repograph/flow.py) attaches callback actions to their registration calls and reports loop inputs and indirect calls. README extraction keeps more setup and example lines together.

These are static observations. Line numbering indicates selected call sites, not runtime order. An outer call can appear before its argument evaluation. Dynamic targets may remain unresolved. A long function can still exceed the source or citation budget.

## Blind review

The image, prompts, previous repository exclusions and scoring rules were locked before source inspection. All six new public projects imported directly through the app and reopened with matching inventories. Each snapshot had some visible files without indexed text. The [case list](0.20-held-out.json) records exact revisions for jpvanhal/inflection, pallets-eco/flask-caching, jshttp/fresh, jshttp/http-errors, unjs/destr and unjs/ufo.

One reviewer checked the first response to each question against pinned source. No replacements or retries were allowed. The app had local Qwen2.5 3B enabled. Five responses reached that model. The other 25 came from built-in routes. This measures the application as configured. There was no hosted inference.

| Task | Full | Partial | Miss | Wrong |
| --- | ---: | ---: | ---: | ---: |
| Purpose and example | 1 | 5 | 0 | 0 |
| Definition or configuration | 6 | 0 | 0 | 0 |
| Behavior | 1 | 2 | 1 | 2 |
| Multi-hop reasoning | 1 | 4 | 0 | 1 |
| Factual total | 9 | 11 | 1 | 3 |

Full requires complete, supported claims. Partial includes incomplete explanations and misplaced citations. Miss means no relevant answer. A material falsehood makes the answer wrong. Four unsupported premises were rejected explicitly. Two received generic abstentions. None led to invented infrastructure or files. All 81 references matched pinned file locations. A matching location does not establish the claim.

- **Complete trace** — withQuery showed URL parsing, spread order for the merged parameters, query encoding and final serialization.
- **Partial trace** — tableize showed the helper calls but omitted the documented output for RawScaledScorer. The fresh trace spent references on date parsing and omitted the weak tag comparison.
- **Wrong answers** — Flask-Caching supports a no-argument bypass predicate. The answer incorrectly generalized the argument-taking form. For http-errors the generated answer about default construction described a supplied error instead. The static 404 trace dropped earlier conditions before a throw.

The prior [0.19 review](FLOW_REVIEW.md) also had 9 fully supported answers and zero complete traces. Different projects and questions prevent a paired comparison.

## Patch after scoring

Version 0.20.1 retains outer conditional guards in Python and JavaScript or TypeScript. It omits a fact if the full guard exceeds the bound. Repeating the 25 questions that originally bypassed generation changed two displayed responses. The tableize trace gained parentheses and the 404 trace retained the earlier alternatives. Constructor selection and custom message handling were still incomplete. The table above retains all original grades. No fresh blind score is available for the patch.

To rerun these now-known cases with the local service running, use the command below. Inspect revision changes before updating reference facts.

```sh
python3 evaluation/repository_review.py --cases evaluation/0.20-held-out.json > /tmp/rg-020.jsonl
```
