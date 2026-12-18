// Frontispiece phone/PC page (reader in file-transfer mode). Phase 1: Status only.
// Compares /.sleep/frontispiece.json with the live pack; reinstalling happens on
// the reader (Plugins → Frontispiece → current pack).
CrossPoint.registerPlugin(async (container, api) => {
  const SITE = "https://invaderfry.github.io/frontispiece/";
  const el = (tag, text) => { const e = document.createElement(tag); if (text) e.textContent = text; return e; };
  container.replaceChildren(el("h2", "Frontispiece"), el("p", "Checking…"));
  const status = container.lastChild;

  let installed = null, live = null, reached = false, note = "";
  try {
    const r = await fetch("/download?path=" + encodeURIComponent("/.sleep/frontispiece.json"));
    if (r.ok) installed = await r.json();
    else if (r.status !== 404) note = `Couldn't read /.sleep/frontispiece.json (HTTP ${r.status}).`;
  } catch (e) { note = "Couldn't read /.sleep/frontispiece.json."; }
  try {
    const r = await api.relay("GET", SITE + "status.json", [], "");
    if (r.status === 200) { reached = true; live = JSON.parse(r.body).current; }
  } catch (e) { /* offline */ }

  const lines = [];
  if (installed) lines.push(`Installed: ${installed.from} to ${installed.to}, revision ${installed.revision}, ${installed.card_count} cards.`);
  else lines.push(note || "No Frontispiece pack installed.");
  if (live) lines.push(`Live: ${live.start} to ${live.end}, revision ${live.revision}.`);
  else lines.push(reached ? "No pack published yet." : "Couldn't reach the Frontispiece site.");
  let verdict = "";
  if (installed && live) {
    verdict = installed.pack_id === live.pack_id && installed.revision === live.revision
      ? "Up to date." : "New pack available: on the reader, open Plugins → Frontispiece and install it.";
  } else if (live) {
    verdict = "Install the current pack from the reader: Plugins → Frontispiece.";
  }
  status.replaceWith(...lines.map(t => el("p", t)), el("p", verdict));
  const link = el("a", "Gallery of every pack");
  link.href = SITE + "gallery/"; link.target = "_blank";
  const p = el("p"); p.append(link); container.append(p);
});
