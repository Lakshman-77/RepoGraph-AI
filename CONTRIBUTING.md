# Contributing to RepoGraph AI

A good first contribution is a tiny Python example that exposes a missing or incorrect call edge. A failing retrieval query with an expected function and source link also helps.

## Set up a branch

Start from a checkout, create a branch with `git switch -c fix/short-description` and follow the [native setup](docs/usage.md). For parser-only work, Python 3.12 and `requirements.txt` are sufficient. The CLI works without extra packages.

## Test a change

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m repograph examples/checkout pricing.calculate_tax
npm ci --prefix web
npm test --prefix web
npm run build --prefix web
```

Use Node.js 24 for the frontend. The browser logic tests run with Node’s built-in test runner and mocked network responses. No model download is needed.

### Checking interface changes

- Try a repository shortcut such as `psf/requests`, a full GitHub URL, and a file or branch URL that should give recovery guidance.
- Check a narrow phone layout and a desktop layout. Navigate with the keyboard and close the mobile menu with Escape.
- Ask a question, expand a source, and compare its first line with the linked commit. Confirm that refresh, clear and undo behave as expected.
- Try stopping a slow request and submitting another question. Check the fallback with the chat profile disabled.

The Python unit suite uses offline fixtures. To check the full stack, follow the [deployment guide](docs/deployment.md). For ranking changes, include before and after results using the same pinned inputs and explain any changes to the labels. Keep the raw measurements available to reviewers.

## Open a pull request

Explain the user-visible problem, describe your approach and list the checks you ran. For interface changes include a desktop and narrow-screen example. For graph changes include a minimal fixture with expected paths, line numbers and any intentionally unresolved calls.

Avoid private repositories, generated reports, credentials, model files and database directories in commits. Only submit code and examples you are permitted to share. See [SECURITY.md](SECURITY.md) for private reports.
