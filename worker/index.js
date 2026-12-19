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

/** Whether GitHub accepts the token for this repo's workflows (a read; dispatch needs write). */
export async function tokenStatus(token, fetcher = fetch) {
  if (!token) return "missing: add the GITHUB_TOKEN secret";
  const r = await fetcher(`https://api.github.com/repos/${REPO}/actions/workflows/draft-pack.yml`, {
    headers: {
      Authorization: `Bearer ${String(token).trim()}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "frontispiece-clock",
    },
  });
  if (r.ok) return "ok";
  if (r.status === 401) return "rejected (401): wrong, expired or revoked; make a new one";
  if (r.status === 403 || r.status === 404) return `no access (${r.status}): give it this repo with Actions: Read and write`;
  return `GitHub answered ${r.status}`;
}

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
    console.log(`dispatched ${workflow}`);
    const status = await packStatus(event.scheduledTime);
    if (status.overdue) console.warn("pack overdue", JSON.stringify(status));
  },

  // GET the Worker's URL to see the live pack, whether it is overdue, and whether the token works.
  async fetch(request, env, ctx) {
    const status = await packStatus(Date.now());
    status.token = await tokenStatus(env.GITHUB_TOKEN);
    return new Response(JSON.stringify(status, null, 1) + "\n", {
      status: status.ok && !status.overdue && status.token === "ok" ? 200 : 503,
      headers: { "Content-Type": "application/json" },
    });
  },
};
