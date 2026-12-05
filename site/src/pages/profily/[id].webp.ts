import {readFileSync} from "node:fs";
import {join} from "node:path";
import type {APIRoute, GetStaticPaths} from "astro";
import {guests, institutions, photos} from "../../lib/profiles";

// Emit an image only when a published page shows it. A portrait of a guest whose card is
// withdrawn, hidden or outside the window is then absent from the build, including the demo.
// The source files live in site/profily/, outside site/public/, which Astro copies in full.
export const getStaticPaths: GetStaticPaths = () => {
  const shown = new Set([...guests.map(guest => guest.id), ...institutions.map(item => item.id)]);
  return Object.keys(photos).filter(id => shown.has(id)).map(id => ({params: {id}}));
};

export const GET: APIRoute = ({params}) =>
  new Response(new Uint8Array(readFileSync(join(process.cwd(), "profily", `${params.id}.webp`))),
    {headers: {"Content-Type": "image/webp"}});
