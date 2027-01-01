// A bounded, anonymous import service. Never forward caller credentials or URLs.
const frontend = "https://lakshman-77.github.io";
const limit = 16 * 1024 * 1024;
const headers = {
  "Access-Control-Allow-Origin": frontend,
  "X-Content-Type-Options": "nosniff",
  "Cache-Control": "no-store",
};
const error = (status, detail) => Response.json({detail}, {status, headers});

export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (request.method !== "GET") return error(405, "Use GET.");
    if (url.pathname === "/") return Response.json({
      service: "RepoGraph AI public repository import",
      workspace: frontend + "/RepoGraph-AI/",
      maxBytes: limit,
    }, {headers});
    const match = /^\/v1\/source\/([a-z0-9][a-z0-9-]{0,38})\/([a-z0-9_.-]{1,100})$/i.exec(url.pathname);
    if (!match || /^\.+$/.test(match[2]) || url.search)
      return error(400, "Use a public GitHub repository root.");
    const origin = request.headers.get("Origin");
    if (origin && origin !== frontend) return error(403, "Use the RepoGraph demo.");
    const repo = match[1] + "/" + match[2];
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 20000);
    try {
      const response = await fetch("https://codeload.github.com/" + repo + "/zip/HEAD", {
        headers: {"User-Agent":"RepoGraph-AI-Public-Demo"},
        redirect: "manual", signal: controller.signal,
      });
      if (response.status === 404) return error(404, "Repository not found. Check the spelling and make sure it is public.");
      if (response.status === 403 || response.status === 429) return error(429, "GitHub is busy. Try again later.");
      if (response.status !== 200 || !response.body ||
          !response.headers.get("Content-Type")?.startsWith("application/zip"))
        return error(502, "GitHub could not provide this archive. Check the repository URL.");
      const overflow = () => {
        controller.abort();
        return error(413, "The public demo accepts archives up to 16 MiB. Try a smaller project.");
      };
      if (Number(response.headers.get("Content-Length")) > limit) return overflow();
      let size = 0;
      const chunks = [];
      for await (const chunk of response.body) {
        size += chunk.length;
        if (size > limit) return overflow();
        chunks.push(chunk);
      }
      return new Response(new Blob(chunks), {headers: {...headers,
        "Content-Type": "application/zip",
        "Content-Disposition": 'attachment; filename="source.zip"',
      }});
    } catch {
      return error(502, "The download did not finish. Try again or use a smaller repository.");
    } finally { clearTimeout(timer); }
  },
};
