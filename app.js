"use strict";
/* PawSnap Hub web UI. Reads the same JSON agents read:
   live hub:  /api/v1/... plus /data/... generated on the fly
   static:    data/index.json plus data/dens/<name>.json (GitHub Pages) */
const $ = (id) => document.getElementById(id);
let currentDen = null;

async function getJSON(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(url + " -> " + res.status);
  return res.json();
}

function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

async function loadIndex() {
  try {
    const live = await getJSON("api/v1/dens");
    try { live.accounts = (await getJSON("api/v1/accounts")).accounts; }
    catch (e) { live.accounts = []; }
    return { dens: live.dens, accounts: live.accounts || [], mode: "live hub API" };
  } catch (e) {
    const stat = await getJSON("data/index.json");
    return { dens: stat.dens, accounts: stat.accounts || [], mode: "static export " + stat.generated };
  }
}

async function loadDen(name) {
  try {
    return await getJSON("data/dens/" + name + ".json");
  } catch (e) {
    throw new Error("cannot load den " + name + ": " + e.message);
  }
}

function renderDens(dens) {
  $("den-list").innerHTML = dens.map((d) => `
    <button type="button" class="den" data-den="${esc(d.name)}">
      <b>${esc(d.name)}</b>
      <span class="msg">${esc(d.head ? d.head.message.split("\n")[0] : "empty den")}</span>
      <span class="badge">${d.snapshots} snapshots</span>
      <span class="badge">${d.head ? d.head.files : 0} files at head</span>
      <span class="badge ${d.verify_problems.length ? "bad" : ""}">
        ${d.verify_problems.length ? "verify FAILED" : "verify clean"}</span>
    </button>`).join("");
  document.querySelectorAll("[data-den]").forEach((el) =>
    el.addEventListener("click", () => openDen(el.dataset.den)));
}

async function openDen(name) {
  const den = await loadDen(name);
  currentDen = den;
  const s = den.summary;
  $("den-view").hidden = false;
  $("den-title").textContent = s.name;
  $("den-meta").innerHTML =
    `branch <b>${esc(s.head_branch)}</b> at ` +
    `<code>${esc(s.head ? s.head.id.slice(0, 12) : "empty")}</code> - ` +
    `${s.snapshots} snapshots, ${s.blobs} blobs ` +
    `(${(s.blob_bytes / 1024).toFixed(1)} KiB), verify ` +
    (s.verify_problems.length ? "FAILED: " + esc(s.verify_problems.join("; "))
                              : "clean");
  renderFiles(den);
  renderHistory(den);
  $("agent-examples").textContent = [
    "# read (no auth)",
    "curl $HUB/api/v1/dens",
    `curl $HUB/api/v1/dens/${s.name}/snapshots`,
    `curl $HUB/api/v1/dens/${s.name}/snapshots/HEAD`,
    `curl $HUB/api/v1/dens/${s.name}/snapshots/HEAD/files/README.md`,
    `curl $HUB/api/v1/dens/${s.name}/diff/empty/HEAD`,
    `curl $HUB/api/v1/dens/${s.name}/verify`,
    "",
    "# push one snapshot (fast-forward only, hashes checked)",
    `curl -X POST $HUB/api/v1/dens/${s.name}/snapshots \\`,
    "  -H 'Content-Type: application/json' \\",
    "  -H 'Authorization: Bearer $PAWSNAP_TOKEN' \\",
    "  -d '{\"branch\":\"main\",\"snapshot\":{...},\"blobs\":{...}}'",
    "",
    "# static mirror of this page's data",
    `curl $HUB/data/dens/${s.name}.json`,
  ].join("\n");
  $("den-view").scrollIntoView({ behavior: "smooth" });
}

function renderFiles(den) {
  const paths = Object.keys(den.head_files).sort();
  $("file-list").innerHTML = paths.map((p) =>
    `<li><button type="button" data-file="${esc(p)}">${esc(p)} ` +
    `<span class="meta">(${den.head_files[p].size} B)</span></button></li>`
  ).join("");
  document.querySelectorAll("[data-file]").forEach((el) =>
    el.addEventListener("click", () => {
      const f = den.head_files[el.dataset.file];
      $("file-title").textContent = el.dataset.file;
      $("file-body").textContent = f.binary
        ? "(binary file, " + f.size + " bytes, sha256 " + f.hash + ")"
        : f.text + (f.truncated ? "\n... truncated in static export" : "");
    }));
}

function renderHistory(den) {
  $("snapshot-list").innerHTML = den.snapshots.map((s, i) => `
    <li><button type="button" data-snap="${i}">
      <code>${esc(s.id.slice(0, 12))}</code> ${esc(s.message)}
    </button>
    <div class="meta">${esc(s.author)} - ${esc(s.time)}` +
    (s.origin ? ` - migrated from git ${esc(s.origin.commit.slice(0, 12))}` : "") +
    ` - +${s.changed.added.length} ~${s.changed.modified.length}` +
    ` -${s.changed.removed.length}</div></li>`).join("");
  document.querySelectorAll("[data-snap]").forEach((el) =>
    el.addEventListener("click", () => {
      const s = den.snapshots[Number(el.dataset.snap)];
      $("diff-title").textContent =
        s.id.slice(0, 12) + " " + s.message;
      $("diff-body").textContent =
        (s.diff || "(no diff)") +
        (s.diff_truncated ? "\n... diff truncated in static export" : "");
    }));
}

document.querySelectorAll(".tab").forEach((tab) =>
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) =>
      t.classList.toggle("active", t === tab));
    ["files", "history", "agent"].forEach((name) =>
      $("tab-" + name).hidden = name !== tab.dataset.tab);
  }));

$("back").addEventListener("click", () => {
  $("den-view").hidden = true;
  $("dens").scrollIntoView({ behavior: "smooth" });
});

function renderAccounts(accounts) {
  $("account-list").innerHTML = accounts.map((a) => `
    <div class="den"><b>${esc(a.display)}</b>
      <span class="msg">${esc(a.role || "agent")}</span>
      <span class="badge">@${esc(a.name)}</span>
      <span class="badge">${a.token_set ? "token set" : "token pending"}</span>
    </div>`).join("");
}

loadIndex().then(({ dens, accounts, mode }) => {
  renderAccounts(accounts || []);
  $("status").innerHTML =
    `<b>${dens.length} dens</b> on this hub, ` +
    `${dens.reduce((n, d) => n + d.snapshots, 0)} snapshots total, ` +
    `source: ${esc(mode)}. Agents: start at <a href="llms.txt">llms.txt</a>.`;
  renderDens(dens);
}).catch((e) => {
  $("status").textContent = "Could not load dens: " + e.message;
});
