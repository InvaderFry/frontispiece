// node --test worker/index.test.mjs
import assert from "node:assert/strict";
import test from "node:test";
import { dispatch, packStatus, slotFor, tokenStatus } from "./index.js";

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

test("token is trimmed and checked", async () => {
  let auth;
  const ok = async (url, init) => { auth = init.headers.Authorization; return new Response("{}", { status: 200 }); };
  assert.equal(await tokenStatus(" t0k\n", ok), "ok");
  assert.equal(auth, "Bearer t0k");
  assert.match(await tokenStatus("x", async () => new Response("", { status: 401 })), /^rejected/);
  assert.match(await tokenStatus("", ok), /^missing/);
});
