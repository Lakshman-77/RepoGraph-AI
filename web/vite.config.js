import { defineConfig } from "vite";
export default defineConfig({
  server: {
    proxy: {
      "^/(workspace|overview|source|chat|demo|route|docs|openapi[.]json|search|ask|healthz|readyz|analyze|index|explore)([/?]|$)":
        "http://127.0.0.1:8774",
    },
  },
});
