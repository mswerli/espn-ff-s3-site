/* Shared by every page: sidebar nav, per-league title, data loading, and the
   table helpers. Loaded from <head> (not deferred) so the sidebar's
   collapsed state is on <html> before the first paint; everything that
   needs the DOM waits for DOMContentLoaded. Page scripts load at the end of
   <body>, after this. */

/* ================= DATA SOURCE =================
   Root-relative, same-origin fetches (DESIGN.md decision #7) - the site
   bucket root is a flat namespace holding the pages alongside the
   Lambda-written CSV/JSON outputs. Root-relative rather than a bare
   filename because pages live one folder down (/history/, /records/, ...)
   and all read the same root-level files. dataUrl() is kept as a
   pass-through so pointing at a different origin - a CDN, another bucket -
   is a one-line change here. */
const DATA_BASE_URL = "/";
const dataUrl = (filename) => DATA_BASE_URL + filename;

function loadData(filename, read) {
  return fetch(dataUrl(filename)).then(res => {
    // A missing file comes back as S3's error document (the landing page's
    // HTML) with a 404 - without this check it would be parsed as data.
    if (!res.ok) throw new Error(`${filename}: HTTP ${res.status}`);
    return read(res);
  });
}
const loadText = (filename) => loadData(filename, res => res.text());
const loadJSON = (filename) => loadData(filename, res => res.json());

/* .catch(reportLoadError("#some-element")) - puts a visible message just
   above that element instead of leaving an empty table. */
function reportLoadError(selector) {
  return (err) => {
    console.error(err);
    const target = document.querySelector(selector);
    if (!target) return;
    const anchor = target.closest(".table-wrapper") || target;
    const p = document.createElement("p");
    p.className = "load-error";
    p.textContent = "Couldn't load this data. Try again in a bit.";
    anchor.before(p);
  };
}

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, c => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));
}

/* ================= NAV ================= */
const PAGES = [
  { href: "/", label: "This Week" },
  { href: "/history/", label: "History" },
  { href: "/head-to-head/", label: "Head to Head" },
  { href: "/records/", label: "Records" },
  { href: "/habits/", label: "Habits" },
  { href: "/advanced/", label: "Advanced" },
  { href: "/analytics/", label: "Acquisitions" }
];

const NAV_STORAGE_KEY = "nav-collapsed";
const narrowScreen = window.matchMedia("(max-width: 768px)");
const root = document.documentElement;

function readStored(key) {
  try { return localStorage.getItem(key); } catch (e) { return null; }
}
function writeStored(key, value) {
  try { localStorage.setItem(key, value); } catch (e) { /* private mode - not remembered */ }
}

// Wide screens: sidebar open unless the visitor collapsed it. Narrow
// screens: always starts closed and slides over the page (nav-open).
if (readStored(NAV_STORAGE_KEY) === "1") root.classList.add("nav-collapsed");

function currentPath() {
  const path = location.pathname.replace(/index\.html$/, "");
  return path.endsWith("/") ? path : path + "/";
}

function navIsOpen() {
  return narrowScreen.matches
    ? root.classList.contains("nav-open")
    : !root.classList.contains("nav-collapsed");
}

function syncNavToggle() {
  const toggle = document.getElementById("nav-toggle");
  if (toggle) toggle.setAttribute("aria-expanded", String(navIsOpen()));
}

function toggleNav() {
  if (narrowScreen.matches) {
    root.classList.toggle("nav-open");
  } else {
    const collapsed = root.classList.toggle("nav-collapsed");
    writeStored(NAV_STORAGE_KEY, collapsed ? "1" : "0");
  }
  syncNavToggle();
}

function closeNavOverlay() {
  root.classList.remove("nav-open");
  syncNavToggle();
}

function buildNav() {
  const sidebar = document.getElementById("sidebar");
  const here = currentPath();
  PAGES.forEach(page => {
    const a = document.createElement("a");
    a.href = page.href;
    a.textContent = page.label;
    if (page.href === here) {
      a.classList.add("active");
      a.setAttribute("aria-current", "page");
    }
    a.addEventListener("click", closeNavOverlay);
    sidebar.appendChild(a);
  });

  document.getElementById("nav-toggle").addEventListener("click", toggleNav);
  document.getElementById("nav-scrim").addEventListener("click", closeNavOverlay);
  document.addEventListener("keydown", e => { if (e.key === "Escape") closeNavOverlay(); });
  narrowScreen.addEventListener("change", closeNavOverlay);
  syncNavToggle();
}

/* ================= SITE CONFIG (per-league title/subtitle) =================
   The last-seen title is replayed from localStorage first so it doesn't
   flash the placeholder on every page navigation; league_config.json then
   confirms or corrects it. */
const SITE_STORAGE_KEY = "site-info";

function applySiteInfo(site) {
  const pageLabel = (PAGES.find(p => p.href === currentPath()) || {}).label;
  if (site.title) {
    document.getElementById("site-title").textContent = site.title;
    document.title = pageLabel ? `${pageLabel} · ${site.title}` : site.title;
  }
  const subtitle = document.getElementById("site-subtitle");
  subtitle.textContent = site.subtitle || "";
  subtitle.hidden = !site.subtitle;
}

function loadSiteInfo() {
  try {
    applySiteInfo(JSON.parse(readStored(SITE_STORAGE_KEY)) || {});
  } catch (e) { /* nothing cached yet */ }

  loadJSON("league_config.json")
    .then(config => {
      const site = config.site || {};
      applySiteInfo(site);
      writeStored(SITE_STORAGE_KEY, JSON.stringify({ title: site.title, subtitle: site.subtitle }));
    })
    .catch(() => { /* league_config.json missing - keep what's showing */ });
}

document.addEventListener("DOMContentLoaded", () => {
  buildNav();
  loadSiteInfo();
});

/* ================= CSV PARSER (handles quotes/commas) ================= */
function parseCSV(csv) {
  const lines = csv.trim().split("\n");
  const headers = lines[0].split(",");
  const rows = lines.slice(1).map(line => {
    let vals = [], cur = "", q = false;
    for (const c of line) {
      if (c === '"') q = !q;
      else if (c === "," && !q) { vals.push(cur); cur = ""; }
      else cur += c;
    }
    vals.push(cur);
    return vals;
  });
  return { headers, rows };
}

/* ================= SORTABLE TABLE ================= */
function makeTableSortable(table) {
  table.classList.add("sortable");
  table.querySelectorAll("th").forEach((th, i) => {
    th.onclick = () => sortTable(table, i);
  });
}

/* Basic sorter: numeric if possible, else string */
function sortTable(table, colIndex) {
  const tbody = table.querySelector("tbody");
  if (!tbody) return;

  const rows = Array.from(tbody.querySelectorAll("tr"));
  const th = table.querySelectorAll("thead th")[colIndex];
  const ascending = !(th && th.dataset && th.dataset.sortDir === "asc");

  // reset all headers dir, set on this one
  table.querySelectorAll("thead th").forEach(h => h.dataset.sortDir = "");
  if (th) th.dataset.sortDir = ascending ? "asc" : "desc";

  const getCell = (tr) => {
    const td = tr.children[colIndex];
    return td ? td.textContent.trim() : "";
  };

  const toNumber = (s) => {
    const cleaned = s.replace(/[%,$]/g, "").replace(/,/g, "").trim();
    const n = Number(cleaned);
    return Number.isFinite(n) ? n : null;
  };

  rows.sort((a, b) => {
    const av = getCell(a);
    const bv = getCell(b);

    const an = toNumber(av);
    const bn = toNumber(bv);

    if (an !== null && bn !== null) {
      return ascending ? (an - bn) : (bn - an);
    }
    return ascending ? av.localeCompare(bv) : bv.localeCompare(av);
  });

  tbody.innerHTML = "";
  rows.forEach(r => tbody.appendChild(r));
}
