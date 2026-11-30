import { defineConfig } from "astro/config";
import { readFileSync } from "node:fs";

const snapshot = JSON.parse(readFileSync(new URL("./src/generated/release.json",import.meta.url),"utf8"));
const mode = process.env.SLANTINDEX_MODE || "observed";
if (!["demo","observed"].includes(mode) || snapshot.mode !== mode) {
  throw new Error("Release provenance differs from build mode. Regenerate the export.");
}
export default defineConfig({output:"static", build:{format:"directory"}, telemetry:false});
