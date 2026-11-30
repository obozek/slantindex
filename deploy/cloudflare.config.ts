import { defineConfig } from "cf/config";

const targets = {
  staging: { name: "slantindex-staging", domain: "staging.slantindex.tap2.dev" },
  production: { name: "slantindex", domain: "slantindex.tap2.dev" },
} as const;

export default defineConfig(({ mode }) => {
  if (mode !== "staging" && mode !== "production") {
    throw new Error("Select staging or production with --mode.");
  }
  const { name, domain } = targets[mode];
  return {
    worker: {
      name,
      compatibilityDate: "2026-11-28",
      domains: [domain],
      workersDev: false,
      previewUrls: false,
    },
  };
});
