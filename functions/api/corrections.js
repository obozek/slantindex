const BODY_LIMIT = 12288;

function reply(message, status) {
  return new Response(message, { status, headers: {
    "Content-Type": "text/plain; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
  }});
}

async function readForm(request) {
  const reader = request.body?.getReader();
  if (!reader) return new URLSearchParams();
  let size = 0;
  const chunks = [];
  while (true) {
    const {value, done} = await reader.read();
    if (done) break;
    size += value.length;
    if (size > BODY_LIMIT) {
      await reader.cancel();
      return null;
    }
    chunks.push(value);
  }
  return new URLSearchParams(await new Blob(chunks).text());
}

function validSource(value) {
  if (!value) return true;
  if (!URL.canParse(value)) return false;
  const link = new URL(value);
  return link.protocol === "https:" && !link.username && !link.password;
}

export async function onRequest({request, env}) {
  if (request.method !== "POST") return reply("Použijte formulář pro opravy.", 405);
  if (!env.CORRECTIONS) return reply("Příjem podnětů není zapnutý.", 503);
  if (request.headers.get("Origin") !== new URL(request.url).origin)
    return reply("Odešlete formulář z tohoto webu.", 403);
  if (request.headers.get("Content-Type")?.split(";")[0] !== "application/x-www-form-urlencoded")
    return reply("Nepodporovaný formát.", 415);
  if (Number(request.headers.get("Content-Length")) > BODY_LIMIT) return reply("Příliš dlouhý podnět.", 413);
  const form = await readForm(request);
  if (!form) return reply("Příliš dlouhý podnět.", 413);
  const target = form.get("target")?.trim() ?? "";
  const release = form.get("release") ?? "";
  const revision = form.get("revision") || null;
  const reason = form.get("reason")?.trim() ?? "";
  const source = form.get("source")?.trim() ?? "";
  if (!/^\/(?!\/)[a-z0-9/#_-]{0,240}$/.test(target) || !/^\d{4}-\d{2}-\d{2}$/.test(release)
      || (revision && !/^[0-9a-f]{40}$/.test(revision)) || reason.length < 10 || reason.length > 1800
      || source.length > 800 || !validSource(source)) return reply("Zkontrolujte údaje a veřejný odkaz HTTPS.", 400);

  const db = env.CORRECTIONS;
  const now = Math.floor(Date.now() / 1000);
  const minute = Math.floor(now / 60);
  const cutoff = now - 90 * 86400;
  const id = crypto.randomUUID();
  try {
    // The shared quota and the private write commit together. The application stores no visitor identifier.
    const results = await db.batch([
      db.prepare("DELETE FROM throttle WHERE minute < ?").bind(minute),
      db.prepare("DELETE FROM submission WHERE (closed IS NOT NULL AND closed < ?) OR (state='pending' AND created < ?)").bind(cutoff, cutoff),
      db.prepare("INSERT INTO throttle VALUES (?,1) ON CONFLICT(minute) DO UPDATE SET used=used+1").bind(minute),
      db.prepare("INSERT INTO submission(id,target,release,build_revision,reason,source,created) SELECT ?,?,?,?,?,?,? WHERE (SELECT used FROM throttle WHERE minute=?) <= 12")
        .bind(id, target, release, revision, reason, source || null, now, minute),
    ]);
    if (results[3].meta.changes !== 1) return reply("Přišlo příliš mnoho podnětů. Zkuste to za minutu.", 429);
  } catch {
    return reply("Úložiště podnětů je dočasně nedostupné. Zkuste to později.", 503);
  }
  return reply("Podnět byl soukromě uložen. Číslo podnětu: " + id, 201);
}
