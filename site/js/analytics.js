/* ============================================================
   ACQUISITIONS: draft, waiver and drop value rankings
============================================================ */
const TOP_N = 20;

const tables = {
  draft: {
    title: "Draft Picks",
    file: "draft_pick_value.csv",
    columns: ["Season", "Owner", "Player", "Position", "Bid", "Started Weeks", "VOR", "Expected VOR", "Surplus"],
    sortBy: "Surplus",
    rows: []
  },
  waiver: {
    title: "Waiver Pickups",
    file: "waiver_pickup_value.csv",
    columns: ["Season", "Week", "Owner", "Player", "Position", "Bid", "Started Weeks", "VOR", "Expected VOR", "Surplus"],
    sortBy: "Surplus",
    rows: []
  },
  drops: {
    title: "Drops",
    file: "dropped_player_value.csv",
    columns: ["Season", "Week", "Owner", "Player", "Position", "Started Weeks", "VOR Let Go", "Started By"],
    sortBy: "VOR Let Go",
    rows: []
  },
  dropTotals: {
    title: "Add/Drop Totals",
    file: "drop_totals.csv",
    columns: ["Season", "Owner", "Adds", "Drops", "Add VOR Gained", "Drop VOR Given Up", "Net VOR"],
    sortBy: "Net VOR",
    sumAcrossSeasons: ["Adds", "Drops", "Add VOR Gained", "Drop VOR Given Up", "Net VOR"],
    rows: []
  }
};

const filterValue = (id) => document.getElementById(id).value;

function toRecords(csv) {
  const { headers, rows } = parseCSV(csv);
  return rows.map(r => Object.fromEntries(headers.map((h, i) => [h, r[i]])));
}

// Season "All" on a totals table: one row per owner, summing their seasons.
function sumBySeason(rows, fields) {
  const byOwner = {};
  rows.forEach(r => {
    const total = byOwner[r.Owner] ||= { Season: "All", Owner: r.Owner, ...Object.fromEntries(fields.map(f => [f, 0])) };
    fields.forEach(f => { total[f] += Number(r[f]); });
  });
  const round = t => Object.fromEntries(Object.entries(t).map(([k, v]) => [k, typeof v === "number" ? Math.round(v * 100) / 100 : v]));
  return Object.values(byOwner).map(round);
}

function topRows(t, season, team, order) {
  const sign = order === "low" ? 1 : -1;
  let rows = t.rows.filter(r => season === "All" || r.Season === season);
  if (season === "All" && t.sumAcrossSeasons) rows = sumBySeason(rows, t.sumAcrossSeasons);
  return rows
    .filter(r => team === "All" || r.Owner === team)
    .sort((a, b) => sign * (Number(a[t.sortBy]) - Number(b[t.sortBy])))
    .slice(0, TOP_N);
}

function render() {
  const t = tables[filterValue("type-filter")];
  const rows = topRows(t, filterValue("season-filter"), filterValue("team-filter"), filterValue("order-filter"));
  const table = document.getElementById("acquisitions-table");

  document.getElementById("table-title").textContent = t.title;
  table.querySelector("thead tr").innerHTML = t.columns.map(c => `<th>${escapeHTML(c)}</th>`).join("");
  table.querySelector("tbody").innerHTML = rows
    .map(r => `<tr>${t.columns.map(c => `<td>${escapeHTML(r[c])}</td>`).join("")}</tr>`)
    .join("");
  document.getElementById("empty-message").hidden = rows.length > 0;
  makeTableSortable(table);
}

function fillOptions(id, values, allFirst) {
  const options = allFirst ? ["All", ...values] : [...values, "All"];
  document.getElementById(id).innerHTML =
    options.map(v => `<option value="${escapeHTML(v)}">${escapeHTML(v)}</option>`).join("");
}

function distinct(field) {
  const values = new Set();
  Object.values(tables).forEach(t => t.rows.forEach(r => values.add(r[field])));
  return [...values].sort();
}

const PRICE_COLUMNS = ["Position", "Picks", "Baseline", "Expected VOR at $1", "Expected VOR per Extra $"];

// Seasons the price table pools: every draft season but the latest (still in progress or not yet drafted).
function renderPrices(rows) {
  const seasons = [...new Set(tables.draft.rows.map(r => r.Season))].sort().slice(0, -1);
  if (seasons.length) {
    document.getElementById("price-title").textContent =
      `What a draft dollar buys (${seasons[0]}-${seasons[seasons.length - 1]}).`;
  }
  const table = document.getElementById("price-table");
  table.querySelector("thead tr").innerHTML = PRICE_COLUMNS.map(c => `<th>${escapeHTML(c)}</th>`).join("");
  table.querySelector("tbody").innerHTML = rows
    .map(r => `<tr>${PRICE_COLUMNS.map(c => `<td>${escapeHTML(r[c])}</td>`).join("")}</tr>`)
    .join("");
}

Promise.all(Object.values(tables).map(t =>
  loadText(t.file)
    .then(csv => { t.rows = toRecords(csv); })
    .catch(reportLoadError("#acquisitions-table"))
)).then(() => {
  fillOptions("season-filter", distinct("Season").reverse(), false);
  fillOptions("team-filter", distinct("Owner"), true);
  render();
  return loadText("position_prices.csv")
    .then(csv => renderPrices(toRecords(csv)))
    .catch(reportLoadError("#price-table"));
});

["type-filter", "season-filter", "team-filter", "order-filter"].forEach(id =>
  document.getElementById(id).addEventListener("change", render)
);
