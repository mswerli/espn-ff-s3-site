/* ============================================================
   ACQUISITIONS: draft pick and waiver pickup surplus rankings
============================================================ */
const DRAFT_COLUMNS = ["Season", "Owner", "Player", "Position", "Bid", "Started Weeks", "VOR", "Expected VOR", "Surplus"];
const WAIVER_COLUMNS = ["Season", "Week", "Owner", "Player", "Position", "Bid", "Started Weeks", "VOR", "Expected VOR", "Surplus"];

const tables = {
  draft: { file: "draft_pick_value.csv", selector: "#draft-table", columns: DRAFT_COLUMNS, rows: [] },
  waiver: { file: "waiver_pickup_value.csv", selector: "#waiver-table", columns: WAIVER_COLUMNS, rows: [] }
};

function toRecords(csv) {
  const { headers, rows } = parseCSV(csv);
  return rows.map(r => Object.fromEntries(headers.map((h, i) => [h, r[i]])));
}

function renderTable(t, season, order) {
  const table = document.querySelector(t.selector);
  table.querySelector("thead tr").innerHTML = t.columns.map(c => `<th>${escapeHTML(c)}</th>`).join("");
  const sign = order === "worst" ? 1 : -1;
  const rows = t.rows
    .filter(r => season === "All" || r.Season === season)
    .sort((a, b) => sign * (Number(a.Surplus) - Number(b.Surplus)));
  table.querySelector("tbody").innerHTML = rows
    .map(r => `<tr>${t.columns.map(c => `<td>${escapeHTML(r[c])}</td>`).join("")}</tr>`)
    .join("");
  makeTableSortable(table);
}

function renderAll() {
  const season = document.getElementById("season-filter").value;
  const order = document.getElementById("order-filter").value;
  Object.values(tables).forEach(t => renderTable(t, season, order));
}

function fillSeasons() {
  const seasons = new Set();
  Object.values(tables).forEach(t => t.rows.forEach(r => seasons.add(r.Season)));
  const sorted = [...seasons].sort().reverse();
  document.getElementById("season-filter").innerHTML =
    sorted.concat("All").map(s => `<option value="${escapeHTML(s)}">${escapeHTML(s)}</option>`).join("");
}

Promise.all(Object.values(tables).map(t =>
  loadText(t.file)
    .then(csv => { t.rows = toRecords(csv); })
    .catch(reportLoadError(t.selector))
)).then(() => {
  fillSeasons();
  renderAll();
});

document.getElementById("season-filter").addEventListener("change", renderAll);
document.getElementById("order-filter").addEventListener("change", renderAll);
