// Frontispiece clock (spec: Phase 2): a Cloudflare Worker whose Cron Triggers start the
// draft and publish workflows through GitHub's workflow_dispatch API. GitHub's own
// schedules stay as a backup; every run is idempotent, so a double start does nothing.
//
// Cron Triggers run in UTC, so each slot is listed at both Central offsets (CST and CDT)
// and the Worker dispatches only when the Chicago clock matches the slot.

export const REPO = "InvaderFry/frontispiece";
export const STATUS_URL = "https://invaderfry.github.io/frontispiece/status.json";
export const OVERDUE_DAYS = 9;
const TOLERANCE_MIN = 20; // a cron may fire a little late

// Chicago local time → workflow. Days: 0 = Sunday.
export const SLOTS = [
  { day: 4, hour: 17, minute: 37, workflow: "draft-pack.yml" },   // Thursday evening
  { day: 5, hour: 9, minute: 17, workflow: "draft-pack.yml" },    // Friday morning backup
  { day: 6, hour: 17, minute: 37, workflow: "publish-pack.yml" }, // Saturday evening
  { day: 0, hour: 9, minute: 17, workflow: "publish-pack.yml" },  // Sunday morning backup
];

const DAYS = { Sun: 0, Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6 };

export function chicago(ms) {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-US", {
      timeZone: "America/Chicago", weekday: "short", hour: "2-digit", minute: "2-digit",
      hourCycle: "h23",
    }).formatToParts(new Date(ms)).map((p) => [p.type, p.value]),
  );
  return { day: DAYS[parts.weekday], hour: Number(parts.hour), minute: Number(parts.minute) };
}

/** The workflow due at this moment, or null (the other-offset firing of the same slot). */
export function slotFor(ms) {
  const t = chicago(ms);
  const now = t.hour * 60 + t.minute;
  const slot = SLOTS.find((s) => s.day === t.day && now >= s.hour * 60 + s.minute
    && now - (s.hour * 60 + s.minute) <= TOLERANCE_MIN);
  return slot ? slot.workflow : null;
}

export async function dispatch(workflow, token, fetcher = fetch) {
  const r = await fetcher(`https://api.github.com/repos/${REPO}/actions/workflows/${workflow}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${String(token || "").trim()}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "frontispiece-clock",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ ref: "main" }),
  });
  if (r.status !== 204) {
    throw new Error(`dispatch ${workflow} failed: ${r.status} ${await r.text()}`);
  }
}

export const CHECK_TTL_MS = 10 * 60 * 1000;
let checkCache = null; // { at, token, value }: one GitHub call per isolate per 10 minutes

/** Whether GitHub accepts the token, and the newest workflow_dispatch run it can see.
 * A read proves the token is accepted, not that it may dispatch (that needs write): the
 * last dispatched run is the evidence that dispatching works. Status-page hits share one
 * cached answer, so public traffic doesn't spend the scheduler's API quota. */
export async function githubStatus(token, ms = Date.now(), fetcher = fetch) {
  if (!token) return { token: "missing: add the GITHUB_TOKEN secret", last_dispatch: null };
  if (checkCache && checkCache.token === token && ms - checkCache.at < CHECK_TTL_MS) return checkCache.value;
  const r = await fetcher(`https://api.github.com/repos/${REPO}/actions/runs?event=workflow_dispatch&per_page=1`, {
    headers: {
      Authorization: `Bearer ${String(token).trim()}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "frontispiece-clock",
    },
  });
  let value;
  if (r.ok) {
    const run = ((await r.json()).workflow_runs || [])[0];
    value = {
      token: "ok",
      last_dispatch: run ? { workflow: run.path || run.name, at: run.created_at, conclusion: run.conclusion } : null,
    };
  } else if (r.status === 401) {
    value = { token: "rejected (401): wrong, expired or revoked; make a new one", last_dispatch: null };
  } else if (r.status === 403 || r.status === 404) {
    value = { token: `no access (${r.status}): give it this repo with Actions: Read and write`, last_dispatch: null };
  } else {
    value = { token: `GitHub answered ${r.status}`, last_dispatch: null };
  }
  checkCache = { at: ms, token, value };
  return value;
}

/** Forget the cached check (tests, and after a dispatch so the page shows it). */
export function clearCheck() { checkCache = null; }

/** Last publish from the live status.json, and whether it is overdue. */
export async function packStatus(ms, fetcher = fetch) {
  const r = await fetcher(STATUS_URL, { cf: { cacheTtl: 0 } });
  if (!r.ok) return { ok: false, error: `status.json: ${r.status}` };
  const s = await r.json();
  const last = s.last_published ? Date.parse(s.last_published) : NaN;
  const days = (ms - last) / 86400000;
  return {
    ok: true,
    current: s.current,
    last_published: s.last_published,
    overdue: !(days <= OVERDUE_DAYS),
  };
}

export default {
  async scheduled(event, env, ctx) {
    const workflow = slotFor(event.scheduledTime);
    if (!workflow) {
      console.log(`no slot at ${new Date(event.scheduledTime).toISOString()} (other UTC offset)`);
      return;
    }
    await dispatch(workflow, env.GITHUB_TOKEN);
    clearCheck();
    console.log(`dispatched ${workflow}`);
    const status = await packStatus(event.scheduledTime);
    if (status.overdue) console.warn("pack overdue", JSON.stringify(status));
  },

  // GET the Worker's URL to see the live pack, whether it is overdue, whether GitHub accepts
  // the token, and the last dispatched run (proof that dispatching works).
  async fetch(request, env, ctx) {
    const now = Date.now();
    const status = await packStatus(now);
    Object.assign(status, await githubStatus(env.GITHUB_TOKEN, now));
    const d = status.last_dispatch;
    status.dispatch_overdue = !(d && (now - Date.parse(d.at)) / 86400000 <= OVERDUE_DAYS);
    return new Response(JSON.stringify(status, null, 1) + "\n", {
      status: status.ok && !status.overdue && status.token === "ok" && !status.dispatch_overdue ? 200 : 503,
      headers: { "Content-Type": "application/json" },
    });
  },
};
