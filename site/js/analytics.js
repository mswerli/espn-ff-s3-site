/* ============================================================
   ACQUISITIONS: draft pick and waiver pickup surplus rankings
============================================================ */
const TOP_N = 20;

const tables = {
  draft: {
    title: "Draft Picks",
    file: "draft_pick_value.csv",
    columns: ["Season", "Owner", "Player", "Position", "Bid", "Started Weeks", "VOR", "Expected VOR", "Surplus"],
    rows: []
  },
  waiver: {
    title: "Waiver Pickups",
    file: "waiver_pickup_value.csv",
    columns: ["Season", "Week", "Owner", "Player", "Position", "Bid", "Started Weeks", "VOR", "Expected VOR", "Surplus"],
    rows: []
  }
};

const filterValue = (id) => document.getElementById(id).value;

function toRecords(csv) {
  const { headers, rows } = parseCSV(csv);
  return rows.map(r => Object.fromEntries(headers.map((h, i) => [h, r[i]])));
}

function topRows(rows, season, team, order) {
  const sign = order === "worst" ? 1 : -1;
  return rows
    .filter(r => season === "All" || r.Season === season)
    .filter(r => team === "All" || r.Owner === team)
    .sort((a, b) => sign * (Number(a.Surplus) - Number(b.Surplus)))
    .slice(0, TOP_N);
}

function render() {
  const t = tables[filterValue("type-filter")];
  const rows = topRows(t.rows, filterValue("season-filter"), filterValue("team-filter"), filterValue("order-filter"));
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

Promise.all(Object.values(tables).map(t =>
  loadText(t.file)
    .then(csv => { t.rows = toRecords(csv); })
    .catch(reportLoadError("#acquisitions-table"))
)).then(() => {
  fillOptions("season-filter", distinct("Season").reverse(), false);
  fillOptions("team-filter", distinct("Owner"), true);
  render();
});

["type-filter", "season-filter", "team-filter", "order-filter"].forEach(id =>
  document.getElementById(id).addEventListener("change", render)
);
