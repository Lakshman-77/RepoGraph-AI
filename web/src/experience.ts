/** Normalize GitHub shortcuts without silently switching a branch link to HEAD. */
export function repositoryURL(value: string) {
  const cleaned = value
    .trim()
    .replace(/^(?:https?:\/\/)?(?:www\.)?github\.com\//i, "")
    .split(/[?#]/)[0]
    .replace(/\/$/, "")
    .replace(/\.git$/i, "");
  if (
    !/^[a-z0-9][a-z0-9-]{0,38}\/[a-z0-9_.-]{1,100}$/i.test(cleaned) ||
    /^\.+$/.test(cleaned.split("/")[1])
  )
    throw Error(
      "Use a public GitHub repository root, such as psf/requests. Remove any branch or file path.",
    );
  return "https://github.com/" + cleaned;
}

export function errorMessage(error: unknown) {
  if (error instanceof TypeError)
    return "Couldn’t reach RepoGraph. Check the local server and try again.";
  const message =
    error instanceof Error ? error.message : "Something went wrong. Try again.";
  if (/HTTP 30[1278]/.test(message))
    return "This repository moved. Paste its current GitHub URL.";
  if (/public repository or commit not found/i.test(message))
    return "Repository not found. Check the spelling and make sure it’s public.";
  if (/too large|limit exceeded|oversized|download limit/i.test(message))
    return "This repository exceeds the local indexing limits. Try a smaller project or open the demo.";
  return message;
}

export function answerText(
  query: string,
  answer: string,
  links: string[] = [],
) {
  return [query, answer, links.map((url, i) => `[${i + 1}] ${url}`).join("\n")]
    .filter(Boolean)
    .join("\n\n");
}

export function restore<T>(key: string): T | null {
  try {
    return JSON.parse(sessionStorage.getItem("rg:" + key) || "null");
  } catch {
    return null;
  }
}
export function remember(key: string, data: unknown) {
  try {
    sessionStorage.removeItem("rg:" + key);
    if (data != null) sessionStorage.setItem("rg:" + key, JSON.stringify(data));
    return true;
  } catch {
    return false;
  }
}

export type Recent = { snapshot: string; repository: string; commit: string };
export function recents(): Recent[] {
  try {
    const list = JSON.parse(localStorage.getItem("rg:recent") || "[]");
    return list
      .filter(
        (r: Recent) =>
          /^[a-f0-9]{64}$/.test(r.snapshot) &&
          /^[a-f0-9]{40}$/.test(r.commit) &&
          typeof r.repository === "string",
      )
      .slice(0, 4);
  } catch {
    return [];
  }
}
export function saveRecent(item?: Recent) {
  try {
    if (!item) localStorage.removeItem("rg:recent");
    else {
      const { repository, snapshot, commit } = item;
      localStorage.setItem(
        "rg:recent",
        JSON.stringify(
          [
            { repository, snapshot, commit },
            ...recents().filter((r) => r.snapshot !== snapshot),
          ].slice(0, 4),
        ),
      );
    }
  } catch {
    /* Reopening by local URL works with browser storage disabled. */
  }
}
