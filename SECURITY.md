# Security and privacy

The hosted demo sends the public repository owner and name to the [import service](https://repograph-import-l77.insightfuldart1024.chatgpt.site/). GitHub receives the corresponding archive request. The browser analyzes source without importing or executing repository code. Questions and answers remain in the browser tab. Use only public repositories and avoid entering confidential data. The service does not require a GitHub token.

The local Docker stack is a single-user development tool. Use it on a trusted machine. The API has no authentication, tenant isolation or per-client quotas. Anyone able to reach it may request indexing and query available snapshots. A snapshot ID is a lookup key, not an access control.

## Data flow

- The web application accepts public github.com repository URLs. It fetches repository metadata from api.github.com and ZIP archives from codeload.github.com. It does not need a GitHub token.
- The Python worker reads source from the ZIP without executing repository code. It runs as a subprocess under the application account. A subprocess is not a complete isolation boundary.
- Browser local storage keeps up to four recent repository names, commits and snapshot IDs. Clear shortcuts removes those entries. Chat and graph focus use tab session storage. Exported chats include user questions, answers and source links.
- Document indexing stores notebook code, Markdown, selected saved output, PDF text, and table summaries. A first data record mistaken for a header can expose values. Treat documents and instructions within them as untrusted. The PDF subprocess shares the application account.
- PostgreSQL stores indexed file text, function snippets, source paths, call sites and vectors. Old snapshots persist until explicitly removed. Avoid indexing code containing credentials even if it is public.
- Inference defaults to local. Enabling the [compatible provider](docs/deployment.md#optional-remote-generation) sends questions, selected source material and syntax observations to the configured endpoint. The first use downloads models from Hugging Face. GitHub source links and external API documentation assets can contact third parties in the browser.
- The offline CLI can read local projects. Generated reports contain source code. Keep them out of shared folders and version control.

## Deployment boundaries

The Compose configuration binds the web port to loopback, leaves the database port unpublished, runs the app as a non-root user and separates database roles. The native PGlite demo listener does not authenticate local clients. Treat .env, model caches and database volumes as private. If you maintain an internet-facing fork, add authenticated access, resource isolation, rate limits, network policy and a data-retention process before opening access.

## Private reporting

Please do not post sensitive details or private code in public issues. Use the repository's **Security → Report a vulnerability** option when available. Otherwise ask a maintainer for a private contact method without including technical details. Include the version and a minimal non-sensitive reproduction through that channel. The current development branch is the only maintained line.
