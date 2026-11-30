import assert from "node:assert/strict";
import { DatabaseSync } from "node:sqlite";
import { readFileSync } from "node:fs";
import test from "node:test";
import { onRequest } from "../functions/api/corrections.js";

function database() {
  const db = new DatabaseSync(":memory:");
  db.exec(readFileSync("deploy/corrections.sql", "utf8"));
  return {db, prepare: sql => ({bind: (...args) => () => db.prepare(sql).run(...args)}),
    batch(statements) {
      db.exec("BEGIN");
      try {
        const results = statements.map(run => ({meta: run()}));
        db.exec("COMMIT");
        return results;
      } catch (error) {
        db.exec("ROLLBACK");
        throw error;
      }
    }};
}
const origin = "https://slantindex-plus.pages.dev";
function submit(db, overrides={}, headers={}) {
  const form = new URLSearchParams({target:"/archiv/", release:"2026-11-27",
    reason:"Synthetic correction fixture", ...overrides});
  return onRequest({request:new Request(origin + "/api/corrections", {
    method:"POST", headers:{Origin:origin,...headers}, body:form}), env:{CORRECTIONS:db}});
}
test("private write validates input, expires old records and rate-limits without IPs", async () => {
  const store = database();
  const old = store.db.prepare("INSERT INTO submission(id,target,release,reason,created) VALUES ('expired','/','2020-01-01','test',0)");
  old.run();
  assert.equal((await submit(store, {target:"//elsewhere"})).status,400);
  assert.equal((await submit(store, {source:"javascript:example"})).status,400);
  assert.equal((await submit(store, {}, {Origin:"https://example.org"})).status,403);
  assert.equal((await submit(store, {reason:"x".repeat(13000)})).status,413);
  const response = await submit(store);
  assert.equal(response.status,201);
  const saved = store.db.prepare("SELECT * FROM submission").all();
  assert.equal(saved.length,1);
  assert.equal(saved[0].state,"pending");
  assert.ok((await response.text()).includes(saved[0].id));
  for (let i=1; i<12; i++) assert.equal((await submit(store)).status,201);
  assert.equal((await submit(store)).status,429);
  assert.equal(store.db.prepare("SELECT count(*) AS n FROM submission").get().n,12);
  const result = await onRequest({request:new Request(origin+"/api/corrections"),env:{CORRECTIONS:store}});
  assert.equal(result.status,405);
  assert.equal((await submit(undefined)).status,503);
  store.db.close();
});
