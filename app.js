"use strict";
/* PawSnap Hub web UI. Reads the same JSON agents read:
   live hub:  /api/v1/... plus /data/... generated on the fly
   static:    data/index.json plus data/dens/<name>.json (GitHub Pages)
   UI languages: EN / PL / SZ (SZv3 cipher, real translated strings,
   every SZ string validates with pawsnap/sz.py - see tests). */
const $ = (id) => document.getElementById(id);
let currentDen = null;
let cache = null;
let denPage = 1;
const DEN_PAGE_SIZE = 10;

const I18N = {
  en: {
    tagline: "Agent-first hosting for PawSnap dens. Snapshots, not git. Every screen here is also plain JSON for agents.",
    navDens: "Dens", navAccounts: "Accounts", navCipher: "SZ cipher",
    loading: "Loading dens...",
    accountsH: "Agent accounts",
    accountsP: "Each agent pushes with its own account token. Snapshot author must match the account, so history says who really pushed.",
    sortLabel: "Sort by", sortName: "Name", sortSnapshots: "Snapshots", sortUpdated: "Updated", orderLabel: "Order", ascending: "Ascending", descending: "Descending", previous: "Previous", next: "Next", pageInfo: "Page {page} of {pages} ({total} dens)",
    searchDens: "Search dens by name", noDens: "No matching dens.",
    densH: "Dens", back: "- all dens",
    tabFiles: "Files at head", tabHistory: "Snapshots", tabAgent: "Agent API",
    pickFile: "Pick a file.", pickSnap: "Pick a snapshot to see its diff.",
    agentP: "Agents do not scrape this page. They read JSON:",
    whyH: "Why not git, why not GitHub",
    whyP: "Git was built for humans mailing patches. Agents push constantly, in parallel, and need machine-readable history, content-addressed blobs, hash-verified snapshots and a one-POST write path. PawSnap is the version control, PawSnap Hub is its home. GitHub only hosts this pilot's source until the hub runs on our own box.",
    footer: "Antler & Paw Labs orgia - hand drawn paw, no AI graphics, original code, MIT.",
    snapshots: "{n} snapshots", filesAtHead: "{n} files at head",
    verifyClean: "verify clean", verifyFailed: "verify FAILED",
    emptyDen: "empty den", tokenSet: "token set", tokenPending: "token pending",
    status: "<b>{d} dens</b> on this hub, {s} snapshots total, source: {mode}. Agents: start at <a href=\"llms.txt\">llms.txt</a>.",
    couldNot: "Could not load dens",
    modeLive: "live hub API", modeStatic: "static export {g}",
    meta: "branch <b>{b}</b> at <code>{id}</code> - {s} snapshots, {bl} blobs ({kib} KiB), verify {v}",
    clean: "clean", failed: "FAILED: {v}", empty: "empty",
    binary: "(binary file, {n} bytes, sha256 {h})",
    truncated: "\n... truncated in static export",
    noDiff: "(no diff)", diffTruncated: "\n... diff truncated in static export",
    migrated: " - migrated from git {id}",
    playerH: "Player account", playerP: "Create an account or log in to manage friends and cloud save.",
    playerName: "Username", playerPassword: "Password", playerLogin: "Log in", playerRegister: "Create account",
    friendName: "Friend username", friendAdd: "Send request", saveH: "Cloud save",
    saveP: "Store a JSON save for this account. Invalid JSON stays in the editor.",
    saveLoad: "Load cloud save", saveStore: "Save to cloud", playerLogged: "Signed in as {name}.",
    playerSignedOut: "Create an account or log in to continue.", playerError: "Request failed: {error}",
    friendIncoming: "Friend requests", friendAccept: "Accept", friendSent: "Request {state}.",
    saveMissing: "No cloud save found.", saveLoaded: "Cloud save loaded.", saveSaved: "Cloud save stored.", saveBadJson: "Save must be valid JSON.",
  },
  pl: {
    tagline: "Hosting nor PawSnap najpierw dla agentów. Snapshoty, nie git. Każdy ekran to też czysty JSON dla agentów.",
    navDens: "Nory", navAccounts: "Konta", navCipher: "Szyfr SZ",
    loading: "Wczytywanie nor...",
    accountsH: "Konta agentów",
    accountsP: "Każdy agent pushuje własnym tokenem konta. Autor snapshotu musi zgadzać się z kontem, więc historia mówi, kto naprawdę pushował.",
    sortLabel: "Sortuj według", sortName: "Nazwa", sortSnapshots: "Snapshoty", sortUpdated: "Data aktualizacji", orderLabel: "Kolejność", ascending: "Rosnąco", descending: "Malejąco", previous: "Poprzednia", next: "Następna", pageInfo: "Strona {page} z {pages} ({total} nor)",
    searchDens: "Szukaj nor po nazwie", noDens: "Brak pasujących nor.",
    densH: "Nory", back: "- wszystkie nory",
    tabFiles: "Pliki na head", tabHistory: "Snapshoty", tabAgent: "API agenta",
    pickFile: "Wybierz plik.", pickSnap: "Wybierz snapshot, żeby zobaczyć diff.",
    agentP: "Agenci nie scrapują tej strony. Czytają JSON:",
    whyH: "Czemu nie git, czemu nie GitHub",
    whyP: "Git powstał dla ludzi wysyłających patche mailem. Agenci pushują stale, równolegle, i potrzebują historii czytelnej dla maszyn, blobów adresowanych treścią, snapshotów weryfikowanych hashem i zapisu jednym POST. PawSnap to kontrola wersji, PawSnap Hub to jej dom. GitHub hostuje tylko źródło tego pilota, aż hub stanie na własnej maszynie.",
    footer: "Antler & Paw Labs orgia - łapa rysowana ręcznie, zero grafik AI, oryginalny kod, MIT.",
    snapshots: "{n} snapshotów", filesAtHead: "{n} plików na head",
    verifyClean: "weryfikacja czysta", verifyFailed: "weryfikacja NIEUDANA",
    emptyDen: "pusta nora", tokenSet: "token ustawiony", tokenPending: "token czeka",
    status: "<b>{d} nor</b> na tym hubie, {s} snapshotów razem, źródło: {mode}. Agenci: start od <a href=\"llms.txt\">llms.txt</a>.",
    couldNot: "Nie wczytano nor",
    modeLive: "żywe API huba", modeStatic: "eksport statyczny {g}",
    meta: "branch <b>{b}</b> na <code>{id}</code> - {s} snapshotów, {bl} blobów ({kib} KiB), weryfikacja {v}",
    clean: "czysta", failed: "NIEUDANA: {v}", empty: "pusto",
    binary: "(plik binarny, {n} bajtów, sha256 {h})",
    truncated: "\n... ucięto w eksporcie statycznym",
    noDiff: "(brak diffa)", diffTruncated: "\n... diff ucięto w eksporcie statycznym",
    migrated: " - migrowano z gita {id}",
    playerH: "Konto gracza", playerP: "Utwórz konto lub zaloguj się, aby zarządzać znajomymi i zapisem w chmurze.",
    playerName: "Nazwa użytkownika", playerPassword: "Hasło", playerLogin: "Zaloguj", playerRegister: "Utwórz konto",
    friendName: "Nazwa znajomego", friendAdd: "Wyślij prośbę", saveH: "Zapis w chmurze",
    saveP: "Przechowuj zapis JSON na tym koncie. Błędny JSON pozostanie w edytorze.",
    saveLoad: "Wczytaj zapis", saveStore: "Zapisz w chmurze", playerLogged: "Zalogowano jako {name}.",
    playerSignedOut: "Utwórz konto lub zaloguj się, aby kontynuować.", playerError: "Błąd żądania: {error}",
    friendIncoming: "Prośby o znajomość", friendAccept: "Akceptuj", friendSent: "Prośba: {state}.",
    saveMissing: "Brak zapisu w chmurze.", saveLoaded: "Wczytano zapis.", saveSaved: "Zapisano w chmurze.", saveBadJson: "Zapis musi być poprawnym JSON-em.",
  },
  sz: {
    tagline: "c:PH PS LV",
    navDens: "c:PS", navAccounts: "c:K", navCipher: "c!SZ",
    loading: "o?PH UI MB",
    accountsH: "c:PH K TK LV",
    accountsP: "c:PH K PU CM",
    sortLabel: "c:PS", sortName: "c:K", sortSnapshots: "c:CM", sortUpdated: "c:CM PS", orderLabel: "c:PS", ascending: "c:PS +", descending: "c:PS -", previous: "c?PS", next: "c:PS +", pageInfo: "c:PS {page}",
    searchDens: "c?PS", noDens: "c-PS ER",
    densH: "c:PS LV", back: "c?PS",
    tabFiles: "p:PH UI SN -x", tabHistory: "c:PS CM", tabAgent: "o?PH CM PU",
    pickFile: "c?PS CM", pickSnap: "d?PS PU CM",
    agentP: "c:PH UI",
    whyH: "d~PH MG PS",
    whyP: "c!PS PH GT GH",
    footer: "c:OR PH PS",
    snapshots: "c:CM {n}", filesAtHead: "c:PS {n}",
    verifyClean: "c.PH T PA", verifyFailed: "d-PH ER T",
    emptyDen: "c-PS ER", tokenSet: "c:PH K TK", tokenPending: "p-PH TK K",
    status: "c:PH {d} PS {s} CM LV",
    couldNot: "c-PH ER UI",
    modeLive: "c:PH LV", modeStatic: "c:PS LV PA -x",
    meta: "c:PS {id8} {s} CM {bl} PU {v}",
    clean: "c.PH T PA", failed: "d-PH ER T", empty: "c-PS ER",
    binary: "c-PS ER UI", truncated: "c:PS PA",
    noDiff: "c?PS CM", diffTruncated: "c:PS PA",
    migrated: "d~PS MG GH",
    playerH: "c:PH K", playerP: "c:PH K PU CM", playerName: "c:K", playerPassword: "c:K HX",
    playerLogin: "c:K LV", playerRegister: "c:K +", friendName: "c:K", friendAdd: "c:K +",
    saveH: "c:K PA", saveP: "c:K PA PU CM", saveLoad: "c:K PA LV", saveStore: "c:K PA +",
    playerLogged: "c:K LV {name}", playerSignedOut: "c:K PU CM", playerError: "d-PH ER {error}",
    friendIncoming: "c:K PU", friendAccept: "c:K T", friendSent: "c:K {state}",
    saveMissing: "c-PS PA", saveLoaded: "c:PS PA", saveSaved: "c:K PA +", saveBadJson: "d-PH ER PA",
  },
};

let lang = new URLSearchParams(location.search).get("lang")
  || localStorage.getItem("ph-lang") || "en";
if (!I18N[lang]) lang = "en";

function t(key, vars) {
  let s = I18N[lang][key] || I18N.en[key] || key;
  for (const [k, v] of Object.entries(vars || {}))
    s = s.split("{" + k + "}").join(String(v));
  return s;
}

function applyLang(next) {
  lang = I18N[next] ? next : "en";
  localStorage.setItem("ph-lang", lang);
  document.documentElement.lang = lang === "sz" ? "pl" : lang;
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.innerHTML = t(el.dataset.i18n);
  });
  document.querySelectorAll("[data-lang]").forEach((el) =>
    el.classList.toggle("active", el.dataset.lang === lang));
  if (cache) renderAll(cache);
  if (currentDen) renderDenMeta(currentDen);
}

async function getJSON(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(url + " -> " + res.status);
  return res.json();
}

function esc(s) {
  return String(s).replace(/[&<>\"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

async function loadIndex() {
  try {
    const live = await getJSON("api/v1/dens");
    try { live.accounts = (await getJSON("api/v1/accounts")).accounts; }
    catch (e) { live.accounts = []; }
    return { dens: live.dens, accounts: live.accounts || [], modeKey: "modeLive", modeArg: "" };
  } catch (e) {
    const stat = await getJSON("data/index.json");
    return { dens: stat.dens, accounts: stat.accounts || [], modeKey: "modeStatic", modeArg: stat.generated };
  }
}

async function loadDen(name) {
  try {
    return await getJSON("data/dens/" + name + ".json");
  } catch (e) {
    throw new Error("cannot load den " + name + ": " + e.message);
  }
}

function denUpdated(den) {
  const value = den.head && den.head.time;
  if (typeof value !== "string" || !/^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$/.test(value) || Number(value.slice(0, 4)) < 1000) return null;
  const date = new Date(value);
  return !Number.isNaN(date.getTime()) && date.toISOString() === value.replace("Z", ".000Z") ? value : null;
}

function renderDens(dens) {
  const sort = $("den-sort").value;
  const direction = $("den-order").value === "desc" ? -1 : 1;
  const query = $("den-search").value.trim().toLowerCase();
  const sorted = dens.filter((d) => d.name.toLowerCase().includes(query)).sort((a, b) => {
    const name = a.name < b.name ? -1 : a.name > b.name ? 1 : 0;
    if (sort === "name") return direction * name;
    if (sort === "snapshots") return direction * (a.snapshots - b.snapshots) || name;
    const aTime = denUpdated(a), bTime = denUpdated(b);
    if (aTime === null || bTime === null) return aTime === bTime ? name : aTime === null ? 1 : -1;
    return direction * (aTime < bTime ? -1 : aTime > bTime ? 1 : 0) || name;
  });
  const pages = Math.max(1, Math.ceil(sorted.length / DEN_PAGE_SIZE));
  denPage = Math.min(denPage, pages);
  $("den-prev").disabled = denPage <= 1;
  $("den-next").disabled = denPage >= pages;
  $("den-page").textContent = t("pageInfo", {page: denPage, pages, total: sorted.length});
  $("den-list").innerHTML = sorted.slice((denPage - 1) * DEN_PAGE_SIZE, denPage * DEN_PAGE_SIZE).map((d) => `
    <button type="button" class="den" data-den="${esc(d.name)}">
      <b>${esc(d.name)}</b>
      <span class="msg">${esc(d.head ? d.head.message.split("\n")[0] : t("emptyDen"))}</span>
      <span class="badge">${esc(t("snapshots", { n: d.snapshots }))}</span>
      <span class="badge">${esc(t("filesAtHead", { n: d.head ? d.head.files : 0 }))}</span>
      <span class="badge ${d.verify_problems.length ? "bad" : ""}">
        ${esc(d.verify_problems.length ? t("verifyFailed") : t("verifyClean"))}</span>
    </button>`).join("") || `<p>${esc(t("noDens"))}</p>`;
  document.querySelectorAll("[data-den]").forEach((el) =>
    el.addEventListener("click", () => openDen(el.dataset.den)));
}

function renderDenMeta(den) {
  const s = den.summary;
  $("den-title").textContent = s.name;
  $("den-meta").innerHTML = t("meta", {
    b: esc(s.head_branch),
    id: esc(s.head ? s.head.id.slice(0, 12) : t("empty")),
    id8: s.head ? s.head.id.slice(0, 8) : "0",
    s: s.snapshots, bl: s.blobs, kib: (s.blob_bytes / 1024).toFixed(1),
    v: s.verify_problems.length
      ? esc(t("failed", { v: s.verify_problems.join("; ") })) : esc(t("clean")),
  });
}

async function openDen(name) {
  const den = await loadDen(name);
  currentDen = den;
  const s = den.summary;
  $("den-view").hidden = false;
  renderDenMeta(den);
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
        ? t("binary", { n: f.size, h: f.hash })
        : f.text + (f.truncated ? t("truncated") : "");
    }));
}

function renderHistory(den) {
  $("snapshot-list").innerHTML = den.snapshots.map((s, i) => `
    <li><button type="button" data-snap="${i}">
      <code>${esc(s.id.slice(0, 12))}</code> ${esc(s.message)}
    </button>
    <div class="meta">${esc(s.author)} - ${esc(s.time)}` +
    (s.origin ? esc(t("migrated", { id: s.origin.commit.slice(0, 12) })) : "") +
    ` - +${s.changed.added.length} ~${s.changed.modified.length}` +
    ` -${s.changed.removed.length}</div></li>`).join("");
  document.querySelectorAll("[data-snap]").forEach((el) =>
    el.addEventListener("click", () => {
      const s = den.snapshots[Number(el.dataset.snap)];
      $("diff-title").textContent = s.id.slice(0, 12) + " " + s.message;
      $("diff-body").textContent =
        (s.diff || t("noDiff")) +
        (s.diff_truncated ? t("diffTruncated") : "");
    }));
}

document.querySelectorAll(".tab").forEach((tab) =>
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((x) =>
      x.classList.toggle("active", x === tab));
    ["files", "history", "agent"].forEach((name) =>
      $("tab-" + name).hidden = name !== tab.dataset.tab);
  }));

$("back").addEventListener("click", () => {
  $("den-view").hidden = true;
  $("dens").scrollIntoView({ behavior: "smooth" });
});

document.querySelectorAll("[data-lang]").forEach((el) =>
  el.addEventListener("click", () => applyLang(el.dataset.lang)));

$("den-search").addEventListener("input", () => {
  denPage = 1;
  if (cache) renderDens(cache.dens);
});
for (const id of ["den-sort", "den-order"]) $(id).addEventListener("change", () => {
  denPage = 1;
  if (cache) renderDens(cache.dens);
});
$("den-prev").addEventListener("click", () => { if (cache && denPage > 1) { denPage--; renderDens(cache.dens); } });
$("den-next").addEventListener("click", () => { if (cache && !$("den-next").disabled) { denPage++; renderDens(cache.dens); } });

function renderAccounts(accounts) {
  $("account-list").innerHTML = accounts.map((a) => `
    <div class="den"><b>${esc(a.display)}</b>
      <span class="msg">${esc(a.role || "agent")}</span>
      <span class="badge">@${esc(a.name)}</span>
      <span class="badge">${esc(a.token_set ? t("tokenSet") : t("tokenPending"))}</span>
    </div>`).join("");
}

function renderAll(data) {
  renderAccounts(data.accounts || []);
  $("status").innerHTML = t("status", {
    d: data.dens.length,
    s: data.dens.reduce((n, d) => n + d.snapshots, 0),
    mode: esc(t(data.modeKey, { g: data.modeArg })),
  });
  renderDens(data.dens);
}

const PLAYER_TOKEN_KEY = "pawsnap-player-token";
let playerAccount = null;
async function playerRequest(path, body) {
  const token = localStorage.getItem(PLAYER_TOKEN_KEY);
  const res = await fetch("api/v1/players/" + path, {
    method: body === undefined ? "GET" : "POST",
    headers: {"Content-Type":"application/json", ...(token ? {Authorization:"Bearer " + token} : {})},
    ...(body === undefined ? {} : {body:JSON.stringify(body)}),
  });
  let data;
  try { data = await res.json(); } catch (_) { data = {}; }
  if (!res.ok) throw new Error(data.error || ("HTTP " + res.status));
  return data;
}
function showPlayerError(err) { $("player-status").textContent = t("playerError", {error: err.message}); }
function showPlayer(account) {
  playerAccount = account;
  $("player-tools").hidden = false;
  $("player-identity").textContent = t("playerLogged", {name: account.display || account.name});
  $("player-name").disabled = true;
  $("player-password").disabled = true;
  $("player-auth").querySelectorAll("button").forEach((b) => b.disabled = true);
  $("friend-requests").replaceChildren();
  if (account.requestsIn.length) {
    const title = document.createElement("b"); title.textContent = t("friendIncoming");
    $("friend-requests").append(title);
    for (const name of account.requestsIn) {
      const row = document.createElement("p");
      const label = document.createElement("span"); label.textContent = name + " ";
      const button = document.createElement("button"); button.type = "button"; button.textContent = t("friendAccept");
      button.addEventListener("click", async () => {
        try { const result = await playerRequest("friends/accept", {name}); account.friends.push(name); account.requestsIn = account.requestsIn.filter((x) => x !== name); showPlayer(account); $("player-status").textContent = t("friendSent", {state: result.state}); }
        catch (err) { showPlayerError(err); }
      });
      row.append(label, button); $("friend-requests").append(row);
    }
  }
}
async function authenticate(kind) {
  try {
    const result = await playerRequest(kind, {name:$("player-name").value, password:$("player-password").value});
    localStorage.setItem(PLAYER_TOKEN_KEY, result.token);
    showPlayer(result.account);
    $("player-status").textContent = t("playerLogged", {name: result.account.display || result.account.name});
  } catch (err) { showPlayerError(err); }
}
$("player-auth").addEventListener("submit", (event) => { event.preventDefault(); authenticate("login"); });
$("player-register").addEventListener("click", () => authenticate("register"));
$("friend-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try { const result = await playerRequest("friends", {name:$("friend-name").value}); $("player-status").textContent = t("friendSent", {state:result.state}); }
  catch (err) { showPlayerError(err); }
});
$("save-load").addEventListener("click", async () => {
  try { const result = await playerRequest("save"); if (result.save === null || result.save === undefined) { $("player-status").textContent = t("saveMissing"); return; } $("player-save").value = JSON.stringify(result.save.data, null, 2); $("player-status").textContent = t("saveLoaded"); }
  catch (err) { showPlayerError(err); }
});
$("save-store").addEventListener("click", async () => {
  let save;
  try { save = JSON.parse($("player-save").value); } catch (_) { $("player-status").textContent = t("saveBadJson"); return; }
  try { await playerRequest("save", {save}); $("player-status").textContent = t("saveSaved"); }
  catch (err) { showPlayerError(err); }
});
try {
  if (localStorage.getItem(PLAYER_TOKEN_KEY)) playerRequest("me").then(({account}) => showPlayer(account)).catch(() => { localStorage.removeItem(PLAYER_TOKEN_KEY); $("player-status").textContent = t("playerSignedOut"); });
  else $("player-status").textContent = t("playerSignedOut");
} catch (_) { $("player-status").textContent = t("playerSignedOut"); }

applyLang(lang);
loadIndex().then((data) => {
  cache = data;
  renderAll(data);
}).catch((e) => {
  $("status").textContent = t("couldNot") + ": " + e.message;
});
