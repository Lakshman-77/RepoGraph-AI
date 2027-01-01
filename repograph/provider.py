"""Operator-selected chat completions transport. Never infer a provider from input."""

import os
from urllib.parse import urlsplit


def provider(url):
    mode = os.getenv("REPOGRAPH_PROVIDER", "local")
    if mode == "local":
        if urlsplit(url).hostname not in {
            "localhost",
            "llm",
            "127.0.0.1",
            "::1",
            "host.docker.internal",
            "local",
        }:
            raise ValueError("Remote inference needs explicit provider configuration")
        return url, "local", {}
    if mode != "compatible":
        raise ValueError("Unknown inference provider")
    endpoint = os.environ["REPOGRAPH_REMOTE_URL"]
    parsed = urlsplit(endpoint)
    model = os.environ["REPOGRAPH_REMOTE_MODEL"].strip()
    token = os.environ["REPOGRAPH_REMOTE_KEY"].strip()
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.query
        or parsed.fragment
        or not model
        or not token
    ):
        raise ValueError("Invalid remote inference configuration")
    return endpoint, model, {"Authorization": "Bearer " + token}
