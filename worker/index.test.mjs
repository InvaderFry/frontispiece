// node --test worker/index.test.mjs
import assert from "node:assert/strict";
import test from "node:test";
import { CHECK_TTL_MS, clearCheck, dispatch, githubStatus, packStatus, slotFor } from "./index.js";

const utc = (s) => Date.parse(s);

test("winter (CST): only the 23:37 UTC firing dispatches", () => {
  assert.equal(slotFor(utc("2026-12-24T23:37:00Z")), "draft-pack.yml"); // Thu 17:37 CST
  assert.equal(slotFor(utc("2026-12-24T22:37:00Z")), null);
  assert.equal(slotFor(utc("2026-12-26T23:38:00Z")), "publish-pack.yml"); // Sat
  assert.equal(slotFor(utc("2026-12-25T15:17:00Z")), "draft-pack.yml"); // Fri 9:17 CST
  assert.equal(slotFor(utc("2026-12-25T14:17:00Z")), null);
  assert.equal(slotFor(utc("2026-12-27T15:17:00Z")), "publish-pack.yml"); // Sun
});

test("summer (CDT): only the 22:37 UTC firing dispatches", () => {
  assert.equal(slotFor(utc("2027-07-01T22:37:00Z")), "draft-pack.yml"); // Thu
  assert.equal(slotFor(utc("2027-07-01T23:37:00Z")), null);
  assert.equal(slotFor(utc("2027-07-04T14:17:00Z")), "publish-pack.yml"); // Sun
  assert.equal(slotFor(utc("2027-07-04T15:17:00Z")), null);
});

test("late firing within tolerance still counts; early does not", () => {
  assert.equal(slotFor(utc("2026-12-24T23:55:00Z")), "draft-pack.yml");
  assert.equal(slotFor(utc("2026-12-24T23:30:00Z")), null);
});

test("dispatch posts to the workflow and fails loudly", async () => {
  const calls = [];
  const ok = async (url, init) => { calls.push([url, init]); return new Response(null, { status: 204 }); };
  await dispatch("draft-pack.yml", "t0k", ok);
  assert.match(calls[0][0], /InvaderFry\/frontispiece\/actions\/workflows\/draft-pack\.yml\/dispatches$/);
  assert.equal(calls[0][1].headers.Authorization, "Bearer t0k");
  assert.deepEqual(JSON.parse(calls[0][1].body), { ref: "main" });
  const bad = async () => new Response("nope", { status: 401 });
  await assert.rejects(dispatch("draft-pack.yml", "x", bad), /401/);
});

test("overdue after nine days", async () => {
  const f = async () => Response.json({ last_published: "2026-12-18T23:26:51Z", current: {} });
  assert.equal((await packStatus(utc("2026-12-27T00:00:00Z"), f)).overdue, false);
  assert.equal((await packStatus(utc("2026-12-29T00:00:00Z"), f)).overdue, true);
});

test("token is trimmed and checked; the last dispatch is reported", async () => {
  clearCheck();
  let auth;
  const runs = { workflow_runs: [{ path: ".github/workflows/draft-pack.yml", created_at: "2026-12-19T20:00:00Z", conclusion: "success" }] };
  const ok = async (url, init) => { auth = init.headers.Authorization; return Response.json(runs); };
  const s = await githubStatus(" t0k\n", 0, ok);
  assert.equal(s.token, "ok");
  assert.equal(auth, "Bearer t0k");
  assert.equal(s.last_dispatch.workflow, ".github/workflows/draft-pack.yml");
  clearCheck();
  assert.match((await githubStatus("x", 0, async () => new Response("", { status: 401 }))).token, /^rejected/);
  assert.match((await githubStatus("", 0, ok)).token, /^missing/);
});

test("the GitHub check is cached for ten minutes", async () => {
  clearCheck();
  let calls = 0;
  const f = async () => { calls += 1; return Response.json({ workflow_runs: [] }); };
  await githubStatus("t", 0, f);
  await githubStatus("t", CHECK_TTL_MS - 1, f);
  assert.equal(calls, 1);
  await githubStatus("t", CHECK_TTL_MS, f);
  assert.equal(calls, 2);
  await githubStatus("other", CHECK_TTL_MS, f); // a replaced token is checked at once
  assert.equal(calls, 3);
});
