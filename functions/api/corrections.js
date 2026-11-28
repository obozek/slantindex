// Pages Functions runs only for this private write endpoint.
const reply = (message, status) => new Response(message, {
  status, headers: {"Content-Type":"text/plain; charset=utf-8","Cache-Control":"no-store"}
});

export async function onRequest({request, env}) {
  if (request.method !== "POST") return reply("Použijte formulář pro opravy.",405);
  if (!env.CORRECTIONS) return reply("Příjem podnětů není zapnutý.",503);
  const url = new URL(request.url);
  if (request.headers.get("Origin") !== url.origin) return reply("Odešlete formulář z tohoto webu.",403);
  if (!(request.headers.get("Content-Type") || "").startsWith("application/x-www-form-urlencoded"))
    return reply("Nepodporovaný formát.",415);
  const max = 12288;
  if (Number(request.headers.get("Content-Length")) > max) return reply("Příliš dlouhý podnět.",413);
  const reader = request.body?.getReader();
  if (!reader) return reply("Prázdný formulář.",400);
  let size=0;
  const chunks=[];
  while (true) {
    const {value,done}=await reader.read();
    if (done) break;
    size+=value.length;
    if (size>max) { await reader.cancel(); return reply("Příliš dlouhý podnět.",413); }
    chunks.push(value);
  }
  const form=new URLSearchParams(await new Blob(chunks).text());
  const target=(form.get("target")||"").trim(), release=form.get("release")||"";
  const reason=(form.get("reason")||"").trim(), source=(form.get("source")||"").trim();
  if (!/^\/(?!\/)[a-z0-9/#_-]{0,240}$/.test(target) || !/^\d{4}-\d{2}-\d{2}$/.test(release)
      || reason.length<10 || reason.length>1800 || source.length>800) return reply("Zkontrolujte vyplněné údaje.",400);
  if (source) {
    try {
      const link=new URL(source);
      if (link.protocol!=="https:"||link.username||link.password) throw Error();
    } catch {return reply("Zadejte veřejný odkaz HTTPS.",400);}
  }
  const db=env.CORRECTIONS, now=Math.floor(Date.now()/1000), minute=Math.floor(now/60);
  const id=crypto.randomUUID();
  // D1 batches are transactional. Use a site-wide quota without recording visitor IPs.
  const results=await db.batch([
    db.prepare("DELETE FROM throttle WHERE minute < ?").bind(minute),
    db.prepare("DELETE FROM submission WHERE (closed IS NOT NULL AND closed < ?) OR (state='pending' AND created < ?)")
      .bind(now-90*86400,now-90*86400),
    db.prepare("INSERT INTO throttle VALUES (?,1) ON CONFLICT(minute) DO UPDATE SET used=used+1").bind(minute),
    db.prepare("INSERT INTO submission(id,target,release,reason,source,created) SELECT ?,?,?,?,?,? WHERE (SELECT used FROM throttle WHERE minute=?) <= 12")
      .bind(id,target,release,reason,source||null,now,minute)
  ]);
  if (results[3].meta.changes!==1) return reply("V této minutě přišlo příliš mnoho podnětů. Zkuste to za minutu.",429);
  return reply("Podnět byl soukromě uložen. Číslo podnětu: "+id,201);
}
