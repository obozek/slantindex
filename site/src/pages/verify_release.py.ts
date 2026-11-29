import verifier from "../../../scripts/verify_release.py?raw";

export function GET() {
  return new Response(verifier, { headers: { "Content-Type": "text/plain; charset=utf-8" } });
}
